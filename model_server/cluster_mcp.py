"""Expose read-only Main Server state and placement planning over MCP stdio."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from .cluster_capacity import model_capacity
from .cluster_plan import evaluate
from .common import model_id, read_json
from .mcp_profile import MCPProfile


class MainStatus:
    def __init__(self, port, key):
        if not 1 <= port <= 65535 or not key or not key.isascii():
            raise ValueError("Supply the local gateway port and a separate status credential.")
        self.url = f"http://127.0.0.1:{port}/manage/cluster-status"
        self.headers = {"Authorization": "Bearer " + key}
        self.http = build_opener(ProxyHandler({}))

    def status(self):
        with self.http.open(Request(self.url, headers=self.headers), timeout=5) as source:
            return json.load(source)

    def capacity(self, name):
        model_id(name)
        nodes = [node for node in self.status()["nodes"] if node["model"] == name]
        ready = [node for node in nodes if node["ready"]]
        return model_capacity(name, len(ready), sum(not node["active"] for node in ready),
                              any(node.get("has_waiting_request") for node in nodes))

    def context_fit(self, name, prompt_tokens, output_tokens):
        model_id(name)
        if any(type(n) is not int or not 0 <= n <= 10_000_000 for n in (prompt_tokens, output_tokens)):
            raise ValueError("Provide measured token counts between zero and ten million.")
        required = prompt_tokens + output_tokens
        nodes = [node for node in self.status()["nodes"] if node["model"] == name and node["ready"]]
        known = [node for node in nodes if node["context_window"] is not None]
        eligible = [node for node in known if node["context_window"] >= required]
        result = "fits" if eligible else "unknown" if len(known) != len(nodes) else "too_large" if known else "unavailable"
        return {"model": name, "required_tokens": required, "result": result,
                "ready_windows": [{"node": node["id"], "context_tokens": node["context_window"]} for node in nodes],
                "eligible_nodes": [node["id"] for node in eligible]}


def serve(main, placement_inventory, public_research=False, profile=None):
    from mcp.server import MCPServer

    server = MCPServer("Robot-System Main")

    @server.tool()
    def cluster_status() -> dict:
        """Read Main's current attached Nodes, ready models, and queue status."""
        return main.status()

    @server.tool()
    def model_availability(model: str) -> dict:
        """Check whether this Main model can currently accept new work and show its queue state."""
        return main.capacity(model)

    @server.tool()
    def check_context(model: str, prompt_tokens: int, output_tokens: int) -> dict:
        """Check measured input and requested output tokens against observed ready Node windows."""
        return main.context_fit(model, prompt_tokens, output_tokens)

    @server.tool()
    def plan_placement() -> dict:
        """Dry-run Main's operator-selected deployment and node inventory. Reserves nothing."""
        if placement_inventory is None:
            return {"result": "not_configured"}
        document = read_json(placement_inventory)
        return evaluate(document["deployment"], document["nodes"], datetime.now(timezone.utc))

    if profile is not None:
        profile.register(server)

    if public_research:
        from .cluster_research import register
        register(server)
    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=18790)
    parser.add_argument("--status-key-file", type=Path, required=True)
    parser.add_argument("--placement-inventory", type=Path, help="Operator-selected deployment and inventory JSON")
    parser.add_argument("--profile", type=Path, help="Approved role instructions and skills directory")
    parser.add_argument("--public-research", action="store_true", help="Allow public queries to the Exa MCP service")
    args = parser.parse_args()
    try:
        profile = MCPProfile.load(args.profile) if args.profile is not None else None
        serve(MainStatus(args.port, args.status_key_file.read_text().strip()), args.placement_inventory,
              args.public_research, profile)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"Main MCP failed: {error}\n")


if __name__ == "__main__":
    main()
