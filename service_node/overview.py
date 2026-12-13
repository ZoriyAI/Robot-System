"""Present scoped Task Orchestrator state without duplicating queue authority."""

from datetime import datetime, timezone
import re

from .manager import GATEWAY_WORKERS


MAX_ROWS = 8
WORK_ITEM_ID = re.compile(r"(?:[a-f0-9]{8}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})")
FULL_TASK_ID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
ROLES = ("queue", "work", "review", "blocked", "terminal")
WORKERS = ("worker-one", "worker-two")


def checked_number(value):
    if type(value) is not int or value < 0:
        raise ValueError("teamStatusUnavailable")
    return value


def fields(value):
    if not isinstance(value, dict):
        raise ValueError("teamStatusUnavailable")
    return value


def item_summary(item):
    item = fields(item)
    task_id, title, role = item.get("id"), item.get("title"), item.get("role")
    if not isinstance(task_id, str) or not WORK_ITEM_ID.fullmatch(task_id) or not isinstance(title, str):
        raise ValueError("teamStatusUnavailable")
    result = {"id": task_id, "title": title[:180], "role": role if role in ROLES else None}
    block_type = item.get("blockType")
    if block_type in ("explicit", "dependency"):
        result["block_type"] = block_type
    return result


def native_page(value):
    data = fields(value)
    page = fields(data.get("page"))
    rows = data.get("items")
    total = checked_number(page.get("total"))
    truncated = page.get("truncated")
    if not isinstance(rows, list) or len(rows) > MAX_ROWS or len(rows) > total or type(truncated) is not bool:
        raise ValueError("teamStatusUnavailable")
    return {"items": [item_summary(row) for row in rows], "total": total, "truncated": truncated}


def lease_state(detail):
    if detail is None:
        return {"state": "unclaimed"}
    detail = fields(detail)
    expired = detail.get("isExpired")
    if type(expired) is not bool:
        raise ValueError("teamStatusUnavailable")
    found = detail.get("claimedBy")
    actor = found.removeprefix("api:") if isinstance(found, str) else None
    actor = next((role for role, name in GATEWAY_WORKERS.items() if actor == name), actor)
    until = detail.get("claimExpiresAt")
    if isinstance(until, str):
        until = datetime.fromisoformat(until).isoformat()
    elif until is not None or not expired:
        raise ValueError("teamStatusUnavailable")
    return {"state": "expired" if expired else "held", "worker": actor if actor in WORKERS else None,
            "expires_at": until}


def task_state(node, config, role, exact_id):
    if len(exact_id) == 8:
        full_id = node.task_operation(config, role, "items_read", {"select": "get", "itemId": exact_id}).get("id")
        if not isinstance(full_id, str) or not FULL_TASK_ID.fullmatch(full_id) or not full_id.startswith(exact_id):
            raise ValueError("teamStatusUnavailable")
        exact_id = full_id
    data = node.task_operation(config, role, "items_read", {"select": "context", "itemId": exact_id})
    item = item_summary(data.get("item"))
    if item["id"] not in (exact_id, exact_id[:8]):
        raise ValueError("teamStatusUnavailable")
    item["id"] = exact_id
    gate = fields(data.get("gateStatus"))
    missing = gate.get("missing")
    if type(gate.get("canAdvance")) is not bool or not isinstance(missing, list):
        raise ValueError("teamStatusUnavailable")
    reason = gate.get("blockedBy")
    blockers = gate.get("blockers", [])
    if not isinstance(blockers, list):
        raise ValueError("teamStatusUnavailable")
    dependency_ids = [id_value for blocker in blockers
                      if isinstance(id_value := fields(blocker).get("id"), str) and FULL_TASK_ID.fullmatch(id_value)]
    return {"item": item, "lease": lease_state(data.get("claimDetail")),
            "gate": {"can_advance": gate["canAdvance"], "missing_note_count": len(missing),
                     "reason": reason if reason in ("table", "dependency", "note", "lease") else None,
                     "dependency_ids": dependency_ids[:MAX_ROWS], "dependency_count": len(blockers)}}


def queue_snapshot(node, config, role):
    data = node.task_operation(config, role, "items_read", {"select": "context", "limit": MAX_ROWS})
    ready = node.task_operation(config, role, "items_read", {"select": "next", "limit": MAX_ROWS})
    claims = fields(data.get("claimSummary"))
    stalled = data.get("stalled")
    if not isinstance(stalled, list):
        raise ValueError("teamStatusUnavailable")
    reason = ready.get("reason")
    return {"ready": native_page(ready), "active": native_page(data.get("active")), "blocked": native_page(data.get("blocked")),
            "wait_reason": reason if reason in ("claim_held", "dependency_unmet") else None,
            "claim_counts": {key: checked_number(claims.get(key)) for key in ("active", "expired", "unclaimed")},
            "waiting_for_notes_on_page": len(stalled)}


def team_status(node, task_id=None, *, role="viewer"):
    if task_id is not None and (not isinstance(task_id, str) or not WORK_ITEM_ID.fullmatch(task_id)):
        raise ValueError("teamStatusTaskId")
    try:
        config = node.load()
        if task_id is None:
            facts = queue_snapshot(node, config, role)
        else:
            facts = task_state(node, config, role, task_id)
        return {"source": "task-orchestrator", "project": config["project"],
                "observed_at": datetime.now(timezone.utc).isoformat(), **facts}
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        raise ValueError("teamStatusUnavailable") from None


def register_status(mcp, node, role):
    @mcp.tool()
    def team_status_read(task_id: str | None = None) -> dict:
        """Read the current project queue, or inspect the lease and gate for a full or short task ID."""
        return team_status(node, task_id, role=role)
