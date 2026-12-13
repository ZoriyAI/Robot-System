"""Register the dedicated team project in the pinned Basic Memory service."""

import os
from pathlib import Path

from basic_memory.config import ConfigManager


def main():
    project = "team"
    root = Path("/state/projects/team")
    manager = ConfigManager()
    known, current = manager.get_project(project)
    if known is None:
        manager.add_project(project, str(root))
    elif Path(current) != root:
        raise ValueError("The team project has an unexpected storage path.")

    os.execvp("basic-memory", ["basic-memory", "mcp", "--transport", "streamable-http",
                             "--host", "0.0.0.0", "--port", "8000", "--path", "/mcp", "--project", project])


if __name__ == "__main__":
    main()
