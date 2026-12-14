"""Record a bounded external review on the native task for an operator to read."""

from hashlib import sha256
import json
import re

from .cloud_review import read_cloud_task, task_projection
from .manager import CLOUD_PROPOSAL_ROLE, TASK_ID
from .shared_attempts import DIGEST


PROPOSAL_TOOL = "cloud_review_submit"
PROPOSAL_ID = re.compile(r"outside-review-[a-f0-9]{32}")
MAX_NOTE_BYTES = 4000
MAX_PAGE = 24
MAX_RESULTS = 6


def encoded(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def proposal(task_id, submission_id, task_sha256, summary, evidence):
    if (not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id)
            or not isinstance(submission_id, str) or not TASK_ID.fullmatch(submission_id)
            or not isinstance(task_sha256, str) or not DIGEST.fullmatch(task_sha256)
            or not isinstance(summary, str) or not 1 <= len(summary.strip()) <= 1600
            or not isinstance(evidence, list) or len(evidence) > 6
            or not all(isinstance(line, str) and 1 <= len(line.strip()) <= 280 for line in evidence)):
        raise ValueError("cloudProposalInput")
    payload = {"schema": 1, "task_id": task_id, "submission_id": submission_id, "task_sha256": task_sha256,
               "summary": summary.strip(), "evidence": [line.strip() for line in evidence]}
    try:
        if len(encoded(payload)) > MAX_NOTE_BYTES:
            raise ValueError("cloudProposalInput")
    except UnicodeError:
        raise ValueError("cloudProposalInput") from None
    return payload


def proposal_id(entry):
    identity = entry["task_id"] + "\n" + entry["submission_id"]
    return "outside-review-" + sha256(identity.encode("ascii")).hexdigest()[:32]


def read_proposal(node, config, role, task_id, key):
    row = node.task_operation(config, role, "notes_read", {"select": "get", "itemId": task_id, "key": key})
    body = row.get("body")
    if (row.get("version") != 1 or row.get("role") != "review" or row.get("key") != key
            or not isinstance(body, str) or len(body) > MAX_NOTE_BYTES):
        raise ValueError("cloudProposalUnavailable")
    try:
        saved = json.loads(body)
        if not isinstance(saved, dict) or type(saved.get("schema")) is not int or saved["schema"] != 1:
            raise ValueError
        valid = proposal(task_id, saved.get("submission_id"), saved.get("task_sha256"), saved.get("summary"), saved.get("evidence"))
        if proposal_id(valid) != key or encoded(valid).decode("utf-8") != body:
            raise ValueError
    except (ValueError, UnicodeError):
        raise ValueError("cloudProposalUnavailable") from None
    return {"receipt_id": key, "receipt_sha256": sha256(encoded(valid)).hexdigest(), **valid}


def submit_proposal(node, task_id, submission_id, task_sha256, summary, evidence):
    entry = proposal(task_id, submission_id, task_sha256, summary, evidence)
    preview = read_cloud_task(node, task_id)
    if preview["sha256"] != task_sha256:
        raise ValueError("cloudProposalStale")
    config = node.load()
    key = proposal_id(entry)
    change = {"op": "upsert", "itemId": task_id, "role": "review", "key": key, "expectedVersion": 0,
              "body": encoded(entry).decode("utf-8"), "idempotencyKey": key}
    acknowledged = None
    try:
        result = node.task_operation(config, CLOUD_PROPOSAL_ROLE, "notes_write", {"atomic": True, "ops": [change]})
        steps = result.get("results")
        if isinstance(steps, list) and len(steps) == 1 and isinstance(steps[0], dict):
            if steps[0].get("ok") is True and steps[0].get("version") == 1:
                acknowledged = steps[0].get("replayed") is True
    except (OSError, ValueError):
        # A lost write response can still have a matching native receipt.
        pass
    try:
        persisted = read_proposal(node, config, CLOUD_PROPOSAL_ROLE, task_id, key)
    except (OSError, ValueError):
        raise ValueError("cloudProposalUnavailable") from None
    if persisted["receipt_sha256"] != sha256(encoded(entry)).hexdigest():
        raise ValueError("cloudProposalConflict")
    return {"task_id": task_id, "receipt_id": key, "receipt_sha256": persisted["receipt_sha256"],
            "disposition": "recovered" if acknowledged is None else "replayed" if acknowledged else "stored"}


def list_proposals(node, task_id):
    config = node.load()
    item = node.visibility_item(config, task_id)
    current_digest = task_projection(item)["sha256"]
    page = node.task_operation(config, "viewer", "notes_read",
                               {"select": "list", "itemId": task_id, "role": "review", "limit": MAX_PAGE})
    rows = page.get("items")
    status = page.get("page")
    if (not isinstance(rows, list) or len(rows) > MAX_PAGE or not isinstance(status, dict)
            or type(status.get("truncated")) is not bool):
        raise ValueError("cloudProposalUnavailable")
    keys = [row["key"] for row in rows if isinstance(row, dict) and isinstance(row.get("key"), str)
            and PROPOSAL_ID.fullmatch(row["key"])]
    reports = [read_proposal(node, config, "viewer", task_id, key) for key in keys[:MAX_RESULTS]]
    return {"task_id": task_id, "proposals": [{**entry, "source_current": entry["task_sha256"] == current_digest}
                                             for entry in reports],
            "truncated": status["truncated"] or len(keys) > MAX_RESULTS}


def register_proposal_submission(server, node):
    from mcp.types import ToolAnnotations

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False))
    def cloud_review_submit(task_id: str, submission_id: str, task_sha256: str, summary: str, evidence: list[str]) -> dict:
        """Return one proposed review for the assigned task. Reuse submission_id when retrying the same report."""
        return submit_proposal(node, task_id, submission_id, task_sha256, summary, evidence)
