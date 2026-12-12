"""Deploy one Main datastore GGUF to a Model Server over a trusted local tunnel."""

import argparse
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import stat
from time import monotonic, sleep

from .cluster_center import refresh_reservation, reserve
from .cluster_store import exclusive, manifest, manifest_digest
from .common import CHUNK, atomic_json, model_id, read_json

ACTIVATION_TIMEOUT = 360
SOCKET_TIMEOUT = 65


class AttachedNode:
    """The administrator supplies a pinned SSH forward and the remote admin key."""

    def __init__(self, port, key):
        if not 1 <= port <= 65535 or not key:
            raise ValueError("Supply the forwarded port and an admin key.")
        self.port = port
        self.key = key

    def request(self, route, body=None):
        headers = {"X-Model-Token": self.key, "Content-Type": "application/json"}
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=20)) as http:
            http.request("GET" if body is None else "POST", route,
                         body=None if body is None else json.dumps(body).encode(), headers=headers)
            with http.getresponse() as reply:
                result = json.load(reply)
                if not 200 <= reply.status < 300:
                    raise RuntimeError(f"Node {route} returned HTTP {reply.status}: {result.get('error', '')}")
                return result

    def upload(self, ident, path, part, renew):
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with (os.fdopen(os.open(path, flags), "rb") as source,
              closing(HTTPConnection("127.0.0.1", self.port, timeout=SOCKET_TIMEOUT)) as http):
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size != part["bytes"]:
                raise ValueError("The Main datastore blob has changed size or type.")
            http.putrequest("PUT", "/manage/upload/" + ident)
            http.putheader("X-Model-Token", self.key)
            http.putheader("X-GGUF-Name", part["name"])
            http.putheader("X-GGUF-SHA256", part["sha256"])
            http.putheader("Content-Length", str(part["bytes"]))
            http.endheaders()
            observed = sha256()
            remaining = part["bytes"]
            while remaining:
                chunk = source.read(min(CHUNK, remaining))
                if not chunk:
                    raise OSError("The Main blob was truncated during transfer.")
                remaining -= len(chunk)
                observed.update(chunk)
                renew()
                http.send(chunk)
            with http.getresponse() as reply:
                if reply.status != 201 or json.load(reply).get("id") != ident:
                    raise RuntimeError(f"Node rejected the model upload (HTTP {reply.status}).")
            if observed.hexdigest() != part["sha256"]:
                raise RuntimeError("The Main blob changed during transfer.")
        return part["bytes"]


def ready_artifact(datastore, ready_file):
    if (ready_file.is_symlink() or not ready_file.is_file()
            or ready_file.resolve().parent != (datastore / "manifests").resolve()):
        raise ValueError("Choose a regular readiness manifest inside the Main datastore.")
    receipt = read_json(ready_file)
    package = manifest(receipt)
    revision = manifest_digest(package)
    if receipt.get("manifest_sha256") != revision:
        raise ValueError("The Main readiness manifest failed verification.")
    parts = package["blobs"]
    if len(parts) != 1:
        raise ValueError("This deployment command supports a single GGUF artifact.")
    return package["id"], parts[0], revision


def installed_match(inventory, ident, part):
    for row in inventory["models"]:
        if row["id"] == ident:
            files = row["files"]
            if len(files) == 1 and files[0]["sha256"] == part["sha256"] and files[0]["bytes"] == part["bytes"]:
                return row
            raise RuntimeError("The node already owns this model ID with different bytes. Choose a new model ID.")
    return None


def checked_status(node, expected_engine):
    status = node.request("/manage/status")
    observed = (status.get("profile_comparison") or {}).get("build")
    if observed != expected_engine:
        raise RuntimeError("Node refused placement: engine_mismatch.")
    return status


def deploy(datastore, ready_file, registry, operation_id, node, node_id, expected_engine, settings):
    node_id = model_id(node_id)
    lock = registry.with_name(f"{registry.name}.deploy-{node_id}.lock")
    with exclusive(lock):
        return deploy_reserved(datastore, ready_file, registry, operation_id, node, node_id, expected_engine, settings)


def deploy_reserved(datastore, ready_file, registry, operation_id, node, node_id, expected_engine, settings):
    ident, part, revision = ready_artifact(datastore, ready_file)
    before = checked_status(node, expected_engine)
    if before["switching"] or (before.get("job") or {}).get("state") == "running":
        raise RuntimeError("Node refused placement: node_busy.")
    cached = installed_match(before, ident, part)
    inspection = {"source": "installed" if cached else "file", "id": ident,
                  "name": part["name"], "bytes": part["bytes"], **settings}
    variant, = node.request("/manage/import/inspect", inspection)["variants"]
    ram = variant["ram"]
    recheck = ram["fit"] == "recheck" and bool(before.get("active"))
    if (ram["fit"] != "ready" and not recheck) or (not cached and not variant["disk"]["fits"]):
        raise RuntimeError("The node lacks the RAM or disk required by this model and context.")
    now = datetime.now(timezone.utc)
    report = {"id": model_id(node_id), "state": "idle",
              "disk_available_bytes": variant["disk"]["available"], "ram_available_bytes": ram["available"],
              "engine_limit_bytes": ram.get("cap", ram["budget"]), "observed_at": now.isoformat(),
              "engine_build": expected_engine, "cached_sha256": [part["sha256"]] if cached else []}
    if recheck:
        # The running engine may be drained first. Only the Node can verify free RAM after it stops.
        report["ram_after_drain_ceiling_bytes"] = before["memory"]["MemTotal"]
    deployment = {"id": ident, "blobs": [part], "engine_build": expected_engine, **settings}
    reservation = reserve(registry, operation_id, deployment, [report], now,
                          observed_layout=cached.get("kv_layout") if cached else None)
    if reservation["plan"]["selected_nodes"] != [node_id]:
        raise RuntimeError(f"Node refused placement: {reservation['plan']['candidates']}")
    lease, = reservation["reservations"]
    if lease["state"] != "held":
        raise RuntimeError("This deployment operation already finished. Use a new operation ID after inspecting the node.")
    refresh_reservation(registry, lease["id"], datetime.now(timezone.utc))
    last_renewal = monotonic()

    def renew():
        nonlocal last_renewal
        if monotonic() - last_renewal >= 30:
            refresh_reservation(registry, lease["id"], datetime.now(timezone.utc))
            last_renewal = monotonic()

    try:
        transfer_start = monotonic()
        sent = 0 if cached else node.upload(ident, datastore / "blobs" / part["sha256"], part, renew)
        transfer_seconds = round(monotonic() - transfer_start, 3)
        if not installed_match(checked_status(node, expected_engine), ident, part):
            raise RuntimeError("The node has no matching verified model after upload.")
        boot_start = monotonic()
        node.request("/manage/activate", {"id": ident, **settings})
        while monotonic() - boot_start < ACTIVATION_TIMEOUT:
            renew()
            status = checked_status(node, expected_engine)
            job = status.get("job") or {}
            if job.get("state") == "error":
                raise RuntimeError(f"Node activation failed: {job.get('message', '')}")
            active = status.get("active")
            if job.get("state") == "done" and active and active["id"] == ident:
                identity = {"package_sha256": revision, "settings": settings, "engine": expected_engine}
                fingerprint = sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                return {"model": ident, "node": node_id, "package_sha256": revision,
                        "deployment_sha256": fingerprint, "blob_sha256": part["sha256"], "transferred_bytes": sent,
                        "transfer_seconds": transfer_seconds, "activation_seconds": round(monotonic()-boot_start, 3),
                        "estimate_bytes": reservation["plan"]["estimated_ram_bytes"], "engine_memory": status["engine_memory"],
                        "active": active}
            sleep(1)
        raise TimeoutError("Node activation did not finish within the test window.")
    finally:
        refresh_reservation(registry, lease["id"], datetime.now(timezone.utc), release=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datastore", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("registry", type=Path)
    parser.add_argument("operation")
    parser.add_argument("--node", required=True)
    parser.add_argument("--node-port", type=int, required=True)
    parser.add_argument("--admin-key-file", type=Path, required=True)
    parser.add_argument("--engine-build", required=True)
    parser.add_argument("--context", type=int, default=8192)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--prompt-threads", type=int)
    parser.add_argument("--kv-cache", choices=("f16", "q8_0"), default="f16")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    settings = {"context": args.context, "kv_cache": args.kv_cache, "threads": args.threads,
                "prompt_threads": args.prompt_threads or args.threads, "repack": "off", "decoding": "standard"}
    try:
        if args.receipt and args.receipt.exists():
            raise ValueError("Choose a new receipt file.")
        node = AttachedNode(args.node_port, args.admin_key_file.read_text().strip())
        result = deploy(args.datastore, args.manifest, args.registry, args.operation, node,
                        args.node, args.engine_build, settings)
        if args.receipt:
            atomic_json(args.receipt, result)
    except (OSError, HTTPException, ValueError, KeyError, TypeError, RuntimeError) as error:
        parser.exit(1, f"Cluster deployment failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
