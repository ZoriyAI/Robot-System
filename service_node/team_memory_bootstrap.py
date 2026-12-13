"""Register the dedicated team project in the pinned Basic Memory service."""

import os
from pathlib import Path
import re

from basic_memory.config import ConfigManager, init_mcp_logging


def main():
    project = "team"
    root = Path("/state/projects/team")
    manager = ConfigManager()
    known, current = manager.get_project(project)
    if known is None:
        manager.add_project(project, str(root))
    elif Path(current) != root:
        raise ValueError("The team project has an unexpected storage path.")

    os.environ["BASIC_MEMORY_MCP_PROJECT"] = project
    os.environ["BASIC_MEMORY_EXPLICIT_ROUTING"] = "true"
    init_mcp_logging()

    import basic_memory.mcp.tools  # Registers the native tools.
    from basic_memory.mcp.server import mcp
    from fastmcp.server.auth.providers.jwt import StaticTokenVerifier

    key = Path("/state/home/.basic-memory/team-mcp.key").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", key):
        raise ValueError("The Team Memory service key is invalid.")
    scope = "team-memory:read"
    mcp.auth = StaticTokenVerifier({key: {"client_id": "robot-system-team-mcp", "scopes": [scope]}},
                                   required_scopes=[scope])
    mcp.instructions = "Read operator-approved project notes in the team vault. Publication remains in Studio."
    mcp.run(transport="streamable-http", show_banner=False, host="0.0.0.0", port=8000, path="/mcp")


if __name__ == "__main__":
    main()
