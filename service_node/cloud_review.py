"""Read a minimal external review task through the scoped native grant."""

from hashlib import sha256
import json

from .manager import CLOUD_REVIEW_ROLE, TASK_ID, QueueUnavailable, cloud_review_tag


CLOUD_TASK_TOOL = "cloud_task_read"


def task_projection(task):
    title, description = task.get("title"), task.get("description")
    if (not isinstance(title, str) or not 1 <= len(title) <= 160
            or not isinstance(description, str) or not 1 <= len(description) <= 3000):
        raise ValueError("cloudReviewTaskUnreadable")
    preview = {"task_id": task["id"], "title": title, "description": description}
    digest = sha256(json.dumps(preview, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    return {**preview, "sha256": digest}


def read_cloud_task(node, task_id):
    if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
        raise ValueError("cloudReviewTaskUnreadable")
    config = node.load()
    try:
        task = node.task_operation(config, CLOUD_REVIEW_ROLE, "items_read", {"select": "get", "itemId": task_id})
    except QueueUnavailable:
        raise ValueError("cloudReviewUnavailable") from None
    except (ValueError, OSError):
        raise ValueError("cloudReviewTaskUnreadable") from None
    tags = task.get("tags")
    if (task.get("id") != task_id or task.get("type") != "task" or not isinstance(tags, list)
            or config["project"] not in tags or cloud_review_tag(config["project"]) not in tags):
        raise ValueError("cloudReviewTaskUnreadable")
    return task_projection(task)


def register_cloud_review(server, node):
    from mcp.types import ToolAnnotations

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    def cloud_task_read(task_id: str) -> dict:
        """Read one task that the operator marked for outside review. Use its full task ID."""
        return read_cloud_task(node, task_id)
