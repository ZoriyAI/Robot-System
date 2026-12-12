"""Evaluate a cluster inventory against a deployment without starting an engine."""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

from .capacity import CACHE_STORAGE, memory_estimate
from .common import DIGEST, ENGINE_BUILD, model_id
from .engine import memory_budget, model_context
from .library import DISK_RESERVE

HEARTBEAT_MAX_AGE = timedelta(seconds=30)
CLOCK_TOLERANCE = timedelta(seconds=5)
NODE_STATES = {"idle", "busy", "draining", "offline"}


def timestamp(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise ValueError("Heartbeat timestamps need an explicit time zone.")
    return result.astimezone(timezone.utc)


def byte_count(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer of at least {minimum}.")
    return value


def digest(value):
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise ValueError("Expected a lowercase SHA-256 digest.")
    return value


def evaluate(deployment, nodes, now):
    """Return per-node gates and a deterministic list of provisional hosts."""
    ident = model_id(deployment["id"])
    context = model_context(deployment["context"])
    cache = deployment.get("kv_cache", "f16")
    if cache not in CACHE_STORAGE:
        raise ValueError("Choose a supported context cache.")
    engine = deployment["engine_build"]
    if not isinstance(engine, str) or not ENGINE_BUILD.fullmatch(engine):
        raise ValueError("Specify the exact compatible engine build.")
    desired = byte_count(deployment.get("replicas", 1), "Requested replicas", minimum=1)
    blobs = {}
    for part in deployment["blobs"]:
        key = digest(part["sha256"])
        if key in blobs:
            raise ValueError("List each unique artifact digest once.")
        blobs[key] = byte_count(part["bytes"], "Artifact size", minimum=1)
    if not blobs:
        raise ValueError("Specify at least one verified artifact.")
    planned_ram = memory_estimate(sum(blobs.values()), context, deployment.get("kv_layout"), cache)
    candidates = []
    known = set()
    for node in nodes:
        name = model_id(node["id"])
        if name in known:
            raise ValueError("Duplicate node ID in the inventory.")
        known.add(name)
        state = node["state"]
        if state not in NODE_STATES:
            raise ValueError("Use a recognized node state.")
        cached = {digest(sha) for sha in node["cached_sha256"]}
        download = sum(size for sha, size in blobs.items() if sha not in cached)
        disk_needed = download + DISK_RESERVE if download else 0
        disk = byte_count(node["disk_available_bytes"], "Available disk")
        available = byte_count(node["ram_available_bytes"], "Available RAM")
        cap = byte_count(node["engine_limit_bytes"], "Engine RAM limit")
        age = now - timestamp(node["observed_at"])
        budget = memory_budget(cap, available)
        after_drain = byte_count(node.get("ram_after_drain_ceiling_bytes", available),
                                 "Post-drain RAM ceiling", minimum=available)
        possible_budget = memory_budget(cap, after_drain)
        reasons = []
        if age < -CLOCK_TOLERANCE or age > HEARTBEAT_MAX_AGE:
            reasons.append("heartbeat_outside_window")
        if state != "idle":
            reasons.append("node_" + state)
        if node["engine_build"] != engine:
            reasons.append("engine_mismatch")
        if planned_ram > possible_budget:
            reasons.append("ram")
        if disk_needed > disk:
            reasons.append("disk")
        candidates.append({
            "node": name,
            "eligible": not reasons,
            "reasons": reasons,
            "engine_budget_bytes": budget,
            "ram_recheck_required": budget < planned_ram <= possible_budget,
            "disk_available_bytes": disk,
            "download_bytes": download,
            "disk_needed_bytes": disk_needed,
        })
    candidates.sort(key=lambda row: (not row["eligible"], row["download_bytes"],
                                     -row["engine_budget_bytes"], row["node"]))
    selected = [row["node"] for row in candidates if row["eligible"]][:desired]
    return {
        "schema": 1,
        "operation": "placement_preview",
        "deployment": ident,
        "context": context,
        "kv_cache": cache,
        "weight_bytes": sum(blobs.values()),
        "estimated_ram_bytes": planned_ram,
        "requested_replicas": desired,
        "selected_nodes": selected,
        "unplaced_replicas": desired - len(selected),
        "candidates": candidates,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path, help="JSON with one deployment and a list of node reports")
    parser.add_argument("--as-of", type=timestamp, help="Use a fixed time to reproduce a recorded inventory")
    args = parser.parse_args()
    try:
        document = json.loads(args.inventory.read_text(encoding="utf-8"))
        result = evaluate(document["deployment"], document["nodes"],
                          args.as_of or datetime.now(timezone.utc))
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
