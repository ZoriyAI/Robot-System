"""Share an Agent Node receipt summary in the native task that owns it."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from typing import Literal

from .manager import GATEWAY_WORKERS
from .overview import FULL_TASK_ID


ATTEMPT_ID = re.compile(r"[a-f0-9]{24}")
RECEIPT_ID = re.compile(r"agent-attempt-[a-f0-9]{32}")
DIGEST = re.compile(r"[a-f0-9]{64}")
MODEL_ID = re.compile(r"[A-Za-z0-9_.-]{1,128}")
OUTCOMES = ("awaiting_review", "runner_failed", "runner_timeout", "invalid_result")
MAX_READ = 6
SCAN_LIMIT = 40
MAX_BODY = 1024


def identifier(value, pattern):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError("teamAttemptInput")
    return value


def timestamp(value):
    if not isinstance(value, str) or len(value) > 40:
        raise ValueError("teamAttemptInput")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("teamAttemptInput") from None
    if parsed.tzinfo is None:
        raise ValueError("teamAttemptInput")
    return parsed.astimezone(timezone.utc).isoformat()


def receipt_key(task_id, worker, claimed_at):
    identity = "\n".join((task_id, worker, claimed_at))
    return "agent-attempt-" + sha256(identity.encode("ascii")).hexdigest()[:32]


def receipt_body(task_id, worker, attempt_id, claimed_at, model, outcome, elapsed_ms, receipt_sha256):
    identifier(task_id, FULL_TASK_ID)
    identifier(attempt_id, ATTEMPT_ID)
    identifier(model, MODEL_ID)
    identifier(receipt_sha256, DIGEST)
    if worker not in GATEWAY_WORKERS or outcome not in OUTCOMES or type(elapsed_ms) is not int or not 0 <= elapsed_ms <= 3_660_000:
        raise ValueError("teamAttemptInput")
    return {"schema": 1, "task_id": task_id, "worker": worker, "attempt_id": attempt_id,
            "claimed_at": timestamp(claimed_at), "model": model, "outcome": outcome, "elapsed_ms": elapsed_ms,
            "receipt_sha256": receipt_sha256}


def submit_attempt(node, role, task_id, attempt_id, claimed_at, model, outcome, elapsed_ms, receipt_sha256):
    entry = receipt_body(task_id, role, attempt_id, claimed_at, model, outcome, elapsed_ms, receipt_sha256)
    config = node.load()
    if not node.attempt_sharing(config):
        raise ValueError("teamAttemptsDisabled")
    principal = GATEWAY_WORKERS[role]
    data = node.task_operation(config, principal, "items_read", {"select": "context", "itemId": task_id})
    item, lease = data.get("item"), data.get("claimDetail")
    if (not isinstance(item, dict) or item.get("id") not in (task_id, task_id[:8]) or item.get("role") != "work"
            or not isinstance(lease, dict) or lease.get("isExpired") is not False
            or lease.get("claimedBy") != "api:" + principal or not lease.get("originalClaimedAt")
            or timestamp(lease["originalClaimedAt"]) != entry["claimed_at"]):
        raise ValueError("teamAttemptLease")
    identity = receipt_key(task_id, role, entry["claimed_at"])
    body = json.dumps(entry, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    change = {"op": "upsert", "itemId": task_id, "key": identity, "role": "work", "body": body,
              "expectedVersion": 0, "idempotencyKey": identity}
    recorded = node.task_operation(config, principal, "notes_write", {"atomic": True, "ops": [change]})
    results = recorded.get("results")
    note = results[0] if isinstance(results, list) and len(results) == 1 else None
    if not isinstance(note, dict) or note.get("ok") is not True or note.get("version") != 1:
        raise ValueError("teamAttemptWrite")
    return {"receipt_id": identity, "task_id": task_id, "attempt_id": attempt_id, "receipt_sha256": receipt_sha256,
            "replayed": note.get("replayed") is True}


def decode_receipt(row, task_id, identity):
    body = row.get("body")
    if (row.get("key") != identity or row.get("role") != "work" or row.get("version") != 1
            or not isinstance(body, str) or len(body) > MAX_BODY):
        raise ValueError("teamAttemptRead")
    try:
        record = json.loads(body)
        if not isinstance(record, dict) or type(record.get("schema")) is not int:
            raise ValueError
        valid = receipt_body(task_id, record.get("worker"), record.get("attempt_id"), record.get("claimed_at"),
                             record.get("model"), record.get("outcome"), record.get("elapsed_ms"), record.get("receipt_sha256"))
    except ValueError:
        raise ValueError("teamAttemptRead") from None
    if record != valid or receipt_key(task_id, record["worker"], record["claimed_at"]) != identity:
        raise ValueError("teamAttemptRead")
    return {"receipt_id": identity, "stored_at": timestamp(row.get("modifiedAt")), **valid}


def visible_notes(node, config, role, task_id, receipt_id):
    request = {"select": "list", "itemId": task_id, "role": "work", "limit": SCAN_LIMIT}
    if receipt_id is not None:
        request["keys"] = [receipt_id]
        request["limit"] = 1
    page = node.task_operation(config, role, "notes_read", request)
    notes, status = page.get("items"), page.get("page")
    if not isinstance(notes, list) or len(notes) > request["limit"] or not isinstance(status, dict) or type(status.get("truncated")) is not bool:
        raise ValueError("teamAttemptRead")
    selected = [note for note in notes if isinstance(note, dict) and isinstance(note.get("key"), str)
                and RECEIPT_ID.fullmatch(note["key"])
                and (receipt_id is None or note["key"] == receipt_id)]
    selected.sort(key=lambda note: timestamp(note.get("modifiedAt")), reverse=True)
    return [note["key"] for note in selected[:MAX_READ]], status["truncated"] or len(selected) > MAX_READ


def read_attempts(node, task_id, receipt_id=None, *, role="viewer"):
    identifier(task_id, FULL_TASK_ID)
    if receipt_id is not None:
        identifier(receipt_id, RECEIPT_ID)
    config = node.load()
    if not node.attempt_sharing(config):
        return {"task_id": task_id, "enabled": False, "attempts": [], "truncated": False}
    native_role = GATEWAY_WORKERS.get(role, role)
    keys, truncated = visible_notes(node, config, native_role, task_id, receipt_id)
    attempts = [decode_receipt(node.task_operation(config, native_role, "notes_read",
                                                  {"select": "get", "itemId": task_id, "key": key}), task_id, key)
                for key in keys]
    return {"task_id": task_id, "enabled": True, "attempts": attempts, "truncated": truncated}


def register_attempts(server, node, role):
    from mcp.types import ToolAnnotations

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    def team_attempt_read(task_id: str, receipt_id: str | None = None) -> dict:
        """Read bounded Agent Node receipt summaries for a task, or one exact receipt reference."""
        return read_attempts(node, task_id, receipt_id, role=role)

    if role in GATEWAY_WORKERS:
        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                                                 idempotentHint=True, openWorldHint=False))
        def team_attempt_submit(task_id: str, attempt_id: str, claimed_at: str, model: str,
                                outcome: Literal["awaiting_review", "runner_failed", "runner_timeout", "invalid_result"],
                                elapsed_ms: int, receipt_sha256: str) -> dict:
            """Attach a single bounded receipt summary while the calling worker holds this exact task lease."""
            return submit_attempt(node, role, task_id, attempt_id, claimed_at, model, outcome, elapsed_ms, receipt_sha256)
