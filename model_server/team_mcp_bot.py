"""Give ZeroClaw scoped read-only evidence through Team MCP."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import UUID

from .mcp_node_probe import unpack
from .mcp_profile import positive_revision
from .team_roles import is_worker_role


def viewer_endpoint(value):
    parts = urlsplit(value)
    if (parts.scheme != "http" or parts.hostname != "127.0.0.1" or not parts.port
            or parts.username or parts.password or parts.query or parts.fragment or parts.path != "/mcp/viewer"):
        raise ValueError("Use a local forwarded Team MCP viewer address.")
    return value


def token_from(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("Use an owner-only file for the viewer token.")
    with path.open("rb") as stream:
        token = stream.read(8193).strip()
    if not 1 <= len(token) <= 8192 or not re.fullmatch(rb"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
        raise ValueError("The viewer token must be a signed JWT.")
    return token.decode("ascii")


async def read_team_receipt(endpoint, token, task_id, revision):
    from httpx2 import AsyncClient
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    async with AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False, timeout=9) as http:
        async with Client(streamable_http_client(endpoint, http_client=http)) as client:
            task = unpack(await client.call_tool("items_read", {"select": "get", "itemId": task_id}))
            skill = unpack(await client.call_tool("skills_read", {"name": "robot-system-agent", "revision": revision}))
    item = task.get("data")
    if task.get("ok") is not True or not isinstance(item, dict) or item.get("id") != task_id:
        raise ValueError("The approved task ID does not match the queue record.")
    markdown = skill.get("markdown")
    if not isinstance(markdown, str) or sha256(markdown.encode()).hexdigest() != skill.get("sha256"):
        raise ValueError("The approved skill has a different SHA-256.")
    return {"task_id": task_id, "skill_sha256": skill["sha256"]}


def note_reference(value):
    if not isinstance(value, str) or not re.fullmatch(r"approved/[0-9a-f]{64}\.md", value):
        raise ValueError("Use an exact approved Team Memory note reference.")
    return value


async def read_team_note(endpoint, token, reference):
    from httpx2 import AsyncClient
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    async with AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False, timeout=9) as http:
        async with Client(streamable_http_client(endpoint, http_client=http)) as client:
            note = unpack(await client.call_tool("bm_read", {
                "identifier": reference, "project": "team", "output_format": "json",
            }))
    content = note.get("content")
    if (note.get("file_path") != reference or not isinstance(content, str)
            or sha256(content.encode("utf-8")).hexdigest() != note.get("checksum")):
        raise ValueError("The stored Team Memory note does not match its reference and SHA-256.")
    return {"reference": reference, "sha256": note["checksum"], "markdown": content}


def github_review_input(pull_request, expected_head):
    if (type(pull_request) is not int or not 1 <= pull_request <= 2_147_483_647
            or not isinstance(expected_head, str) or not re.fullmatch(r"[0-9a-f]{40}", expected_head)):
        raise ValueError("Provide one pull request number and its exact commit SHA.")
    return {"pull_request": pull_request, "expected_head": expected_head}


async def read_github_review(endpoint, token, review):
    from httpx2 import AsyncClient
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    async with AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False, timeout=38) as http:
        async with Client(streamable_http_client(endpoint, http_client=http)) as client:
            result = unpack(await client.call_tool("github_checks_read", review))
    if result.get("source") != "github-actions" or result.get("pull_request") != review["pull_request"]:
        raise ValueError("The GitHub evidence did not match the configured pull request.")
    state, head, run = result.get("state"), result.get("head_sha"), result.get("run")
    if state not in ("reported", "head_changed", "no_run") or not isinstance(head, str) or not re.fullmatch(r"[0-9a-f]{40}", head):
        raise ValueError("The GitHub evidence returned an invalid commit state.")
    view = {"pull_request": review["pull_request"], "head_sha": head, "state": state}
    if state != "reported":
        return view
    if head != review["expected_head"] or not isinstance(run, dict) or not isinstance(run.get("jobs"), list):
        raise ValueError("The GitHub evidence did not match the expected commit.")
    checked = run["jobs"]
    return {**view, "run_id": run["id"], "run_attempt": run["attempt"], "workflow_status": run["status"],
            "workflow_conclusion": run["conclusion"], "passing_jobs": sum(row.get("conclusion") == "success" for row in checked),
            "job_total": run["job_total"], "job_list_complete": not run["jobs_truncated"], "association": run["scope"]}


def shared_attempt_query(task_id, receipt_id):
    if not isinstance(receipt_id, str) or not re.fullmatch(r"agent-attempt-[a-f0-9]{32}", receipt_id):
        raise ValueError("Provide the exact Agent Node receipt ID.")
    return {"task_id": str(UUID(task_id)), "receipt_id": receipt_id}


async def read_agent_attempt(endpoint, token, query):
    from httpx2 import AsyncClient
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    async with AsyncClient(headers={"Authorization": "Bearer " + token}, trust_env=False, timeout=10) as http:
        async with Client(streamable_http_client(endpoint, http_client=http)) as client:
            result = unpack(await client.call_tool("team_attempt_read", query))
    entries = result.get("attempts")
    if result.get("enabled") is not True or result.get("task_id") != query["task_id"] or not isinstance(entries, list) or len(entries) != 1:
        raise ValueError("The team queue did not return the exact requested receipt.")
    item = entries[0]
    if (not isinstance(item, dict) or any(item.get(key) != value for key, value in query.items())
            or not is_worker_role(item.get("worker"))
            or item.get("outcome") not in ("awaiting_review", "runner_failed", "runner_timeout", "invalid_result")
            or not isinstance(item.get("receipt_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", item["receipt_sha256"])):
        raise ValueError("The team queue returned an invalid attempt summary.")
    return {key: item[key] for key in ("task_id", "receipt_id", "worker", "outcome", "receipt_sha256")}


def serve(endpoint, token, task_id, revision, note=None, github=None, attempt=None):
    from mcp.server import MCPServer

    server = MCPServer("Robot-System Team MCP review")

    if attempt is not None:
        @server.tool()
        async def read_agent_attempt_receipt() -> dict:
            """Read the exact assigned Agent Node receipt using Team MCP viewer access."""
            return await read_agent_attempt(endpoint, token, attempt)
    elif github is not None:
        @server.tool()
        async def read_github_review_checks() -> dict:
            """Read the current GitHub workflow result for this assigned PR and verify its exact commit."""
            return await read_github_review(endpoint, token, github)
    elif note is not None:
        @server.tool()
        async def read_approved_note() -> dict:
            """Read a verified project note as context through the Team MCP viewer role."""
            return await read_team_note(endpoint, token, note)
    else:
        @server.tool()
        async def read_shared_receipt() -> dict:
            """Read the selected project task ID and verify the approved skill hash through Team MCP."""
            return await read_team_receipt(endpoint, token, task_id, revision)

    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--task-id")
    source.add_argument("--note-reference")
    source.add_argument("--github-pr", type=int)
    source.add_argument("--attempt-task")
    parser.add_argument("--expected-head")
    parser.add_argument("--attempt-receipt")
    parser.add_argument("--revision", type=int, default=1)
    args = parser.parse_args()
    try:
        if args.expected_head and args.github_pr is None:
            raise ValueError("The expected GitHub commit requires a pull request number.")
        if args.attempt_receipt and args.attempt_task is None:
            raise ValueError("The receipt lookup requires a task ID.")
        review = github_review_input(args.github_pr, args.expected_head) if args.github_pr is not None else None
        attempt = shared_attempt_query(args.attempt_task, args.attempt_receipt) if args.attempt_task is not None else None
        serve(viewer_endpoint(args.endpoint), token_from(args.token_file),
              str(UUID(args.task_id)) if args.task_id is not None else None, positive_revision(args.revision),
              note_reference(args.note_reference) if args.note_reference is not None else None, review, attempt)
    except (ImportError, OSError, ValueError) as error:
        parser.exit(1, f"Team MCP bot adapter: {error}\n")


if __name__ == "__main__":
    main()
