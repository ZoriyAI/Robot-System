"""Operate the Service Node on its Ubuntu machine."""

import argparse
import json
from pathlib import Path
from subprocess import SubprocessError

from .manager import DEFAULT_TASK_PORT, ServiceNode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True, help="Private directory for this service node")
    commands = parser.add_subparsers(dest="command", required=True)
    initialize = commands.add_parser("init", help="Create the local configuration and access keys")
    initialize.add_argument("--task-port", type=int, default=DEFAULT_TASK_PORT)
    commands.add_parser("start", help="Start the pinned task and memory services")
    commands.add_parser("check", help="Read the task queue and the Basic Memory project")
    commands.add_parser("stop", help="Stop services and retain task and memory volumes")
    args = parser.parse_args()
    node = ServiceNode(args.state)
    try:
        if args.command == "init":
            result = node.initialize(args.task_port)
        else:
            result = getattr(node, args.command)()
    except (OSError, ValueError, SubprocessError) as error:
        parser.exit(1, f"Service Node: {error}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
