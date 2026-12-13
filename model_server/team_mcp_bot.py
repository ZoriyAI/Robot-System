"""Provide a ZeroClaw bot with one read-only Team MCP task and skill receipt."""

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


def serve(endpoint, token, task_id, revision):
    from mcp.server import MCPServer

    server = MCPServer("Robot-System Team MCP review")

    @server.tool()
    async def read_shared_receipt() -> dict:
        """Read the selected project task ID and verify the approved skill hash through Team MCP."""
        return await read_team_receipt(endpoint, token, task_id, revision)

    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--revision", type=int, default=1)
    args = parser.parse_args()
    try:
        serve(viewer_endpoint(args.endpoint), token_from(args.token_file), str(UUID(args.task_id)),
              positive_revision(args.revision))
    except (ImportError, OSError, ValueError) as error:
        parser.exit(1, f"Team MCP bot adapter: {error}\n")


if __name__ == "__main__":
    main()
