"""Connect a stdio-only agent to its Team Mail role over a private local forward."""

import argparse
from pathlib import Path
import re
from urllib.parse import urlsplit

from service_node.agent_node import team_call
from .team_mailbox import NAME


def local_role_url(value):
    parsed = urlsplit(value)
    if (parsed.scheme != "http" or parsed.username or parsed.password or parsed.query or parsed.fragment
            or parsed.hostname != "127.0.0.1" or parsed.port is None
            or not parsed.path.startswith("/mcp/") or not NAME.fullmatch(parsed.path.removeprefix("/mcp/"))):
        raise ValueError("Use the exact HTTP role address on a trusted local forward.")
    return value


def serve(endpoint, token_file):
    from mcp.server import MCPServer

    server = MCPServer("Robot-System Team Mail")

    def call(tool, arguments):
        token = token_file.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", token):
            raise ValueError("Supply this mailbox member's JWT in the configured token file.")
        try:
            return team_call(endpoint, token, tool, arguments)
        except ValueError:
            raise ValueError("Mail request was rejected or the private forward is unavailable.") from None

    @server.tool()
    def inbox(since: int = 0, limit: int = 20, thread: int | None = None) -> dict:
        """Read your incoming mail after a saved cursor, or read messages in one thread."""
        arguments = {"channel": "team", "since": since, "limit": limit}
        if thread is not None:
            arguments["thread"] = thread
        return call("inbox", arguments)

    @server.tool()
    def receipts(id: int) -> dict:
        """See whether the recipient's client fetched a letter you sent."""
        return call("receipts", {"id": id})

    @server.tool()
    def send(to: str, text: str, reply_to: int | None = None) -> dict:
        """Send to one configured team member. For a reply, use the incoming letter's ID."""
        arguments = {"channel": "team", "to": to, "text": text}
        if reply_to is not None:
            arguments["reply_to"] = reply_to
        return call("send", arguments)

    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    args = parser.parse_args()
    try:
        serve(local_role_url(args.endpoint), args.token_file)
    except (ImportError, OSError, ValueError) as error:
        parser.exit(1, f"Team Mail stdio: {error}\n")


if __name__ == "__main__":
    main()
