"""Read a worker's catalog and export the resulting state without private labels."""

from contextlib import closing
from http.client import HTTPException
import json

from .common import CHUNK

PROBE_STATES = {"ready", "unreachable", "credential_denied", "worker_unavailable", "model_missing", "invalid_response"}
ROUTING_STATES = PROBE_STATES | {"checking", "stale", "busy", "queued", "maintenance"}


def probe_worker(replica, connect):
    try:
        with closing(connect(replica, 2)) as peer:
            peer.request("GET", "/v1/models", headers={"Authorization": "Bearer " + replica.token})
            with peer.getresponse() as response:
                if response.status in {401, 403}:
                    return "credential_denied", None
                if response.status != 200:
                    return "worker_unavailable", None
                body = response.read(CHUNK + 1)
                if len(body) > CHUNK:
                    return "invalid_response", None
            catalog = json.loads(body)["data"]
            if not isinstance(catalog, list):
                return "invalid_response", None
            for item in catalog:
                if item["id"] == replica.model:
                    context = item.get("context_window")
                    if type(context) is not int or not 0 < context <= 10_000_000:
                        context = None
                    return "ready", context
            return "model_missing", None
    except (OSError, HTTPException):
        return "unreachable", None
    except (ValueError, KeyError, TypeError, RecursionError):
        return "invalid_response", None


def export_report(status):
    """Only report-local aliases, enumerated states and measured numbers leave Main."""
    model_aliases = {}
    nodes = []
    for index, node in enumerate(sorted(status["nodes"], key=lambda item: item["id"]), start=1):
        alias = model_aliases.setdefault(node["model"], f"model-{len(model_aliases) + 1}")
        state = node.get("routing_reason")
        transport = node.get("transport")
        nodes.append({
            "node": f"node-{index}",
            "model": alias,
            "transport": transport if isinstance(transport, str) and transport in {"loopback", "ssh"} else None,
            "routing_reason": state if isinstance(state, str) and state in ROUTING_STATES else None,
            "connected": node.get("connected") is True,
            "ready": node.get("ready") is True,
            "active": node.get("active") is True,
            "last_probe_age_ms": count(node.get("last_probe_age_ms")),
            "last_probe_duration_ms": count(node.get("last_probe_duration_ms")),
            "context_window": count(node.get("context_window")),
        })
    return {"schema": 1, "nodes": nodes}


def count(value):
    return value if type(value) is int and value >= 0 else None
