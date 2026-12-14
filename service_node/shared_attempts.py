"""Share an Agent Node receipt summary in the native task that owns it."""

from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from typing import Literal

from model_server.team_roles import gateway_worker, is_worker_role
from .attempt_usage import TOKEN_FIELDS, validated_usage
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
    if not is_worker_role(worker) or outcome not in OUTCOMES or type(elapsed_ms) is not int or not 0 <= elapsed_ms <= 3_660_000:
        raise ValueError("teamAttemptInput")
    return {"schema": 1, "task_id": task_id, "worker": worker, "attempt_id": attempt_id,
            "claimed_at": timestamp(claimed_at), "model": model, "outcome": outcome, "elapsed_ms": elapsed_ms,
            "receipt_sha256": receipt_sha256}


def usage_key(receipt_id):
    return "agent-usage-" + receipt_id.removeprefix("agent-attempt-")


def submit_attempt(node, role, task_id, attempt_id, claimed_at, model, outcome, elapsed_ms, receipt_sha256, usage=None):
    entry = receipt_body(task_id, role, attempt_id, claimed_at, model, outcome, elapsed_ms, receipt_sha256)
    if usage is not None:
        usage = validated_usage(usage)
    config = node.load()
    if not node.attempt_sharing(config):
        raise ValueError("teamAttemptsDisabled")
    principal = gateway_worker(role)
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
    operations = [change]
    if usage is not None:
        key = usage_key(identity)
        measured = {"schema": 1, "task_id": task_id, "receipt_id": identity, "receipt_sha256": receipt_sha256, "usage": usage}
        operations.append({**change, "key": key, "idempotencyKey": key,
                           "body": json.dumps(measured, ensure_ascii=True, sort_keys=True, separators=(",", ":"))})
    recorded = node.task_operation(config, principal, "notes_write", {"atomic": True, "ops": operations})
    results = recorded.get("results")
    if (not isinstance(results, list) or len(results) != len(operations)
            or any(not isinstance(note, dict) or note.get("ok") is not True or note.get("version") != 1 for note in results)):
        raise ValueError("teamAttemptWrite")
    return {"receipt_id": identity, "task_id": task_id, "attempt_id": attempt_id, "receipt_sha256": receipt_sha256,
            "replayed": all(note.get("replayed") is True for note in results), "usage_recorded": usage is not None}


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
    native_role = gateway_worker(role) if is_worker_role(role) else role
    keys, truncated = visible_notes(node, config, native_role, task_id, receipt_id)
    attempts = [decode_receipt(node.task_operation(config, native_role, "notes_read",
                                                  {"select": "get", "itemId": task_id, "key": key}), task_id, key)
                for key in keys]
    return {"task_id": task_id, "enabled": True, "attempts": attempts, "truncated": truncated}


def read_usage_note(node, config, role, attempt, key):
    result = node.task_operation(config, role, "notes_read", {"select": "get", "itemId": attempt["task_id"], "key": key})
    body = result.get("body")
    if (result.get("key") != key or result.get("version") != 1 or result.get("role") != "work"
            or not isinstance(body, str) or len(body) > MAX_BODY):
        raise ValueError("teamAttemptUsage")
    stored = json.loads(body)
    if (not isinstance(stored, dict) or set(stored) != {"schema", "task_id", "receipt_id", "receipt_sha256", "usage"}
            or type(stored.get("schema")) is not int or stored["schema"] != 1
            or any(stored.get(field) != attempt[field] for field in ("task_id", "receipt_id", "receipt_sha256"))):
        raise ValueError("teamAttemptUsage")
    return validated_usage(stored["usage"])


def task_attempt_metrics(node, task_id, receipt_id=None, *, role="viewer"):
    view = read_attempts(node, task_id, receipt_id, role=role)
    attempts = view["attempts"]
    usage = []
    if attempts:
        config = node.load()
        native_role = gateway_worker(role) if is_worker_role(role) else role
        bindings = {usage_key(attempt["receipt_id"]): attempt for attempt in attempts}
        page = node.task_operation(config, native_role, "notes_read",
                                   {"select": "list", "itemId": task_id, "role": "work", "keys": list(bindings), "limit": MAX_READ})
        notes, pagination = page.get("items"), page.get("page")
        if (not isinstance(notes, list) or len(notes) > MAX_READ
                or not isinstance(pagination, dict) or pagination.get("truncated") is not False):
            raise ValueError("teamAttemptUsage")
        confirmed_keys = {item.get("key") for item in notes if isinstance(item, dict) and isinstance(item.get("key"), str)}
        usage = [read_usage_note(node, config, native_role, attempt, key)
                 for key, attempt in bindings.items() if key in confirmed_keys]
    complete = sum(item["metered_steps"] == item["observed_steps"] for item in usage)
    totals = {}
    for name in TOKEN_FIELDS:
        measured = [item[name] for item in usage if item[name] is not None]
        totals[name] = sum(measured) if measured else None
    return {"task_id": task_id, "enabled": view["enabled"], "truncated": view["truncated"], "attempts": len(attempts),
            "outcomes": {name: sum(attempt["outcome"] == name for attempt in attempts) for name in OUTCOMES},
            "adapter_ms_sum": sum(attempt["elapsed_ms"] for attempt in attempts) if attempts else None,
            "usage": {"attempts_with_counters": len(usage), "fully_metered_attempts": complete,
                      "coverage_complete": bool(attempts) and complete == len(attempts) and not view["truncated"],
                      "metered_steps": sum(item["metered_steps"] for item in usage),
                      "observed_steps": sum(item["observed_steps"] for item in usage), "known_totals": totals}}


def register_attempts(server, node, role):
    from mcp.types import ToolAnnotations

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    def team_attempt_read(task_id: str, receipt_id: str | None = None) -> dict:
        """Read bounded Agent Node receipt summaries for a task, or one exact receipt reference."""
        return read_attempts(node, task_id, receipt_id, role=role)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    def team_attempt_metrics_read(task_id: str, receipt_id: str | None = None) -> dict:
        """Read measured adapter durations, outcomes and token coverage for a task or exact receipt."""
        return task_attempt_metrics(node, task_id, receipt_id, role=role)

    if is_worker_role(role):
        @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                                                 idempotentHint=True, openWorldHint=False))
        def team_attempt_submit(task_id: str, attempt_id: str, claimed_at: str, model: str,
                                outcome: Literal["awaiting_review", "runner_failed", "runner_timeout", "invalid_result"],
                                elapsed_ms: int, receipt_sha256: str, usage: dict | None = None) -> dict:
            """Attach a single bounded receipt summary while the calling worker holds this exact task lease."""
            return submit_attempt(node, role, task_id, attempt_id, claimed_at, model, outcome, elapsed_ms, receipt_sha256, usage)
