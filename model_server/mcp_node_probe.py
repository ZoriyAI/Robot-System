"""Check a local MCP Node using the same SDK as an agent client."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from .mcp_node import load_node


async def inspect_node(url, token, identity):
    from httpx2 import AsyncClient
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client

    async with AsyncClient(headers={"Authorization": f"Bearer {token}"}, trust_env=False, timeout=5) as http:
        async with Client(streamable_http_client(url, http_client=http)) as client:
            instructions = unpack(await client.call_tool("cluster_instructions", {}))
            catalog = unpack(await client.call_tool("skills_list", {}))
            status = unpack(await client.call_tool("cluster_status", {}))
            if (instructions["profile_sha256"] != identity["profile_sha256"]
                    or catalog["profile_sha256"] != identity["profile_sha256"]
                    or sha256(instructions["markdown"].encode()).hexdigest() != instructions["sha256"]):
                raise ValueError("The MCP Node returned a different operating profile.")
            skill_hashes = []
            for entry in catalog["skills"]:
                skill = unpack(await client.call_tool("skills_read", {"name": entry["name"], "revision": entry["revision"]}))
                if sha256(skill["markdown"].encode()).hexdigest() != entry["sha256"]:
                    raise ValueError("The MCP Node returned different skill bytes.")
                skill_hashes.append(entry["sha256"])
            return {"profile": identity, "instructions_sha256": instructions["sha256"],
                    "skill_count": len(skill_hashes), "node_count": len(status["nodes"]),
                    "ready_nodes": sum(node["ready"] for node in status["nodes"])}


def unpack(result):
    if result.is_error:
        raise ValueError("The MCP Node could not complete an approved tool call.")
    if isinstance(result.structured_content, dict):
        return result.structured_content
    for item in result.content:
        if hasattr(item, "text"):
            value = json.loads(item.text)
            if isinstance(value, dict):
                return value
    raise ValueError("The MCP Node returned an unexpected tool result.")


def main():
    import anyio

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path)
    args = parser.parse_args()
    try:
        _, config, profile = load_node(args.settings)
        token = sys.stdin.readline(8193).strip()
        if not token or len(token) > 8192:
            raise ValueError("Supply a scoped MCP token on standard input.")
        port = config["gateways"]["mcp-node"]["port"]
        result = anyio.run(inspect_node, f"http://127.0.0.1:{port}/mcp", token, profile)
    except (ValueError, OSError, ImportError, ExceptionGroup):
        parser.exit(1, "MCP Node readiness check failed.\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
