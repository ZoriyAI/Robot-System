"""Create and verify the Robot-System datastore image format in a regular file."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import stat
import struct

from .cluster_store import manifest, sync_directory
from .common import CHUNK, read_json

BLOCK = 4096
MAGIC = b"ROBOTDS\x00"
VERSION = 1
HEADER = struct.Struct("<8sII32s")
MAX_INDEX = 1024**2


def aligned(offset):
    return ((offset + BLOCK - 1) // BLOCK) * BLOCK


def encode_index(package):
    return json.dumps(package, sort_keys=True, separators=(",", ":")).encode("utf-8")


def regular(path):
    source = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")
    if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
        source.close()
        raise ValueError("Datastore prototypes use regular image files.")
    return source


def copy_blob(source, part, output=None):
    left = part["bytes"]
    digest = sha256()
    while left:
        data = source.read(min(CHUNK, left))
        if not data:
            raise ValueError("The image or source blob ended early.")
        digest.update(data)
        if output is not None:
            output.write(data)
        left -= len(data)
    if not secrets.compare_digest(digest.hexdigest(), part["sha256"]):
        raise ValueError(f"Blob {part['name']} failed its checksum.")


def create_image(image, document, store):
    package = manifest(document)
    index = encode_index(package)
    if len(index) > MAX_INDEX:
        raise ValueError("The datastore index is too large.")
    with image.open("xb") as output:
        output.write(bytes(BLOCK))
        output.write(index)
        for part in package["blobs"]:
            output.write(bytes(aligned(output.tell()) - output.tell()))
            with regular(store / "blobs" / part["sha256"]) as data:
                if os.fstat(data.fileno()).st_size != part["bytes"]:
                    raise ValueError("A stored blob has a different size.")
                copy_blob(data, part, output)
        output.flush()
        os.fsync(output.fileno())
        output.seek(0)
        output.write(HEADER.pack(MAGIC, VERSION, len(index), sha256(index).digest()))
        output.flush()
        os.fsync(output.fileno())
    sync_directory(image.parent)
    return package


def verify_image(image):
    with regular(image) as source:
        raw = source.read(HEADER.size)
        if len(raw) != HEADER.size:
            raise ValueError("The datastore image has an incomplete superblock.")
        magic, version, index_size, expected = HEADER.unpack(raw)
        if magic != MAGIC or version != VERSION or not 1 <= index_size <= MAX_INDEX:
            raise ValueError("The image has no supported, committed Robot-System superblock.")
        source.seek(BLOCK)
        index = source.read(index_size)
        if not secrets.compare_digest(sha256(index).digest(), expected):
            raise ValueError("The datastore index checksum differs.")
        package = manifest(json.loads(index))
        if encode_index(package) != index:
            raise ValueError("The datastore index is not canonical.")
        for part in package["blobs"]:
            source.seek(aligned(source.tell()))
            copy_blob(source, part)
        if source.tell() != os.fstat(source.fileno()).st_size:
            raise ValueError("The image length differs from its file table.")
    return package


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    create = sub.add_parser("create", help="Create a new regular image from verified local blobs")
    create.add_argument("image", type=Path)
    create.add_argument("manifest", type=Path)
    create.add_argument("store", type=Path)
    verify = sub.add_parser("verify", help="Reopen and verify the image and every blob")
    verify.add_argument("image", type=Path)
    args = parser.parse_args()
    try:
        if args.operation == "create":
            result = create_image(args.image, read_json(args.manifest), args.store)
        else:
            result = verify_image(args.image)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps({"format": "Robot-System Datastore", "version": VERSION,
                      "operation": args.operation, "package": result}, indent=2))


if __name__ == "__main__":
    main()
