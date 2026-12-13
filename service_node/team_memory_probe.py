"""Read the team library through the pinned native MCP server."""

import asyncio
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from fastmcp import Client


URL = "http://127.0.0.1:8000/mcp"


def check_access():
    hello = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                        "clientInfo": {"name": "robot-system-team-memory", "version": "1"}}}
    request = Request(URL, headers={"Accept": "application/json, text/event-stream", "Content-Type": "application/json"},
                      data=json.dumps(hello).encode())
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=5):
            pass
    except HTTPError as error:
        if error.code == 401:
            return
        raise
    raise ValueError("Team Memory allowed a direct request without its service credential.")


async def check():
    check_access()
    key = Path("/state/home/.basic-memory/team-mcp.key").read_text(encoding="ascii").strip()
    async with Client(URL, auth=key) as client:
        tools = await client.list_tools()
        by_name = {tool.name: tool for tool in tools}
        names = ("bm_read", "bm_list", "bm_search")
        if any(name not in by_name for name in names) or any(
                tool.annotations is None or tool.annotations.readOnlyHint is not True for tool in tools):
            raise ValueError("The team vault did not expose its read-only tool catalog.")
        await client.call_tool("bm_list", {"project": "team"})
    print(json.dumps({"project": "team", "read_only": True, "requires_credential": True}))


if __name__ == "__main__":
    asyncio.run(check())
