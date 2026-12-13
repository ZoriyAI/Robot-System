"""Run an actual memory tool inside the private Basic Memory container."""

import asyncio
import json

from fastmcp import Client


async def check():
    async with Client("http://127.0.0.1:8000/mcp") as client:
        await client.call_tool("bm_list", {"project": "main"})
    print(json.dumps({"project": "main", "read": True}))


if __name__ == "__main__":
    asyncio.run(check())
