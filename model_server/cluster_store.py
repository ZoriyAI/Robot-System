"""Copy and verify immutable model packages between explicitly selected local datastores."""

import argparse
from contextlib import contextmanager
import fcntl
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import stat
from uuid import uuid4

from .cluster_plan import byte_count, digest
from .common import atomic_json, model_id, read_json
from .hub_import import ImportIssue
from .library import copy_weight, saved_length

GGUF_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}\.gguf")


def manifest(document):
    ident = model_id(document["id"])
    parts = []
    names = set()
    for entry in document["blobs"]:
        name = entry["name"]
        if not isinstance(name, str) or not GGUF_NAME.fullmatch(name) or name in names:
            raise ValueError("Use unique GGUF filenames within the package.")
        names.add(name)
        parts.append({"name": name, "sha256": digest(entry["sha256"]),
                      "bytes": byte_count(entry["bytes"], "Artifact size", minimum=1)})
    if not parts:
        raise ValueError("The package needs at least one verified GGUF file.")
    return {"schema": 1, "id": ident, "blobs": parts}


def manifest_digest(package):
    encoded = json.dumps(manifest(package), sort_keys=True, separators=(",", ":")).encode()
    return sha256(encoded).hexdigest()


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


@contextmanager
def exclusive(path):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError("Datastore locks must be regular files.")
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def verified(path, part):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
        info = os.fstat(source.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_size != part["bytes"]
                or file_digest(source, "sha256").hexdigest() != part["sha256"]):
            raise ValueError(f"Stored blob {part['sha256']} failed its integrity check.")


def transfer(source, target, part):
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with exclusive(target.with_suffix(".lock")):
        if target.exists() or target.is_symlink():
            verified(target, part)
            return {"sha256": part["sha256"], "copied_bytes": 0,
                    "resumed_bytes": 0, "state": "reused"}
        pending = target.with_suffix(".part")
        offset = saved_length(pending, part["bytes"])
        with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as payload:
            info = os.fstat(payload.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != part["bytes"]:
                raise ValueError("The source file size differs from the registered artifact.")
            payload.seek(offset)
            try:
                copy_weight(payload, pending, part["bytes"], lambda _: None,
                            expected=part["sha256"], resume_at=offset)
            except ImportIssue as error:
                if error.code == "gguf_digest":
                    pending.replace(pending.with_suffix(f".failed-{uuid4().hex}"))
                    sync_directory(target.parent)
                raise
        pending.chmod(0o444)
        pending.replace(target)
        sync_directory(target.parent)
        return {"sha256": part["sha256"], "copied_bytes": part["bytes"] - offset,
                "resumed_bytes": offset, "state": "verified"}


def store_package(document, source, target, *, from_store):
    """Verify all files before publishing the immutable local readiness manifest."""
    package = manifest(document)
    single_file = not from_store and source.is_file()
    if single_file and len(package["blobs"]) != 1:
        raise ValueError("A source file can only supply a single-part manifest.")
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest_sha = manifest_digest(package)
    files = []
    for part in package["blobs"]:
        sha = part["sha256"]
        original = source / "blobs" / sha if from_store else source if single_file else source / part["name"]
        files.append(transfer(original, target / "blobs" / sha, part))
    ready_dir = target / "manifests"
    ready_dir.mkdir(mode=0o700, exist_ok=True)
    ready = ready_dir / f"{package['id']}-{manifest_sha}.json"
    expected = {**package, "manifest_sha256": manifest_sha}
    with exclusive(ready.with_suffix(".lock")):
        if ready.exists() or ready.is_symlink():
            if ready.is_symlink():
                raise ValueError("Readiness records must be regular local files.")
            if read_json(ready) != expected:
                raise ValueError("The existing readiness record differs from its manifest.")
        else:
            atomic_json(ready, expected)
            sync_directory(ready_dir)
    return {"id": package["id"], "manifest_sha256": manifest_sha,
            "state": "files_verified", "artifacts": files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("ingest", "sync"))
    parser.add_argument("manifest", type=Path)
    parser.add_argument("source", type=Path, help="Source directory or one GGUF file when using ingest")
    parser.add_argument("datastore", type=Path)
    args = parser.parse_args()
    try:
        result = store_package(read_json(args.manifest), args.source, args.datastore,
                               from_store=args.mode == "sync")
    except (OSError, KeyError, TypeError, ValueError, ImportIssue) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
