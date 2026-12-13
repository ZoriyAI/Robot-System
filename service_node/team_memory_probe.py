"""Read the team library through the pinned native MCP server."""

import asyncio
import json

from fastmcp import Client


async def check():
    async with Client("http://127.0.0.1:8000/mcp") as client:
        tools = await client.list_tools()
        by_name = {tool.name: tool for tool in tools}
        names = ("bm_read", "bm_list", "bm_search")
        if any(name not in by_name for name in names) or any(
                tool.annotations is None or tool.annotations.readOnlyHint is not True for tool in tools):
            raise ValueError("The team vault did not expose its read-only tool catalog.")
        await client.call_tool("bm_list", {"project": "team"})
    print(json.dumps({"project": "team", "read_only": True}))


if __name__ == "__main__":
    asyncio.run(check())
