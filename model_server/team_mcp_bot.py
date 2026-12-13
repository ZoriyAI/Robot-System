"""Give ZeroClaw a read-only Team MCP task receipt or approved note."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import UUID

from .mcp_node_probe import unpack
from .mcp_profile import positive_revision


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


def serve(endpoint, token, task_id, revision, note=None):
    from mcp.server import MCPServer

    server = MCPServer("Robot-System Team MCP review")

    if note is not None:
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
    parser.add_argument("--revision", type=int, default=1)
    args = parser.parse_args()
    try:
        serve(viewer_endpoint(args.endpoint), token_from(args.token_file),
              str(UUID(args.task_id)) if args.task_id is not None else None, positive_revision(args.revision),
              note_reference(args.note_reference) if args.note_reference is not None else None)
    except (ImportError, OSError, ValueError) as error:
        parser.exit(1, f"Team MCP bot adapter: {error}\n")


if __name__ == "__main__":
    main()
