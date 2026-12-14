"""Operate the Service Node on its Ubuntu machine."""

import argparse
import json
from pathlib import Path
from subprocess import SubprocessError

from .manager import DEFAULT_TASK_PORT, ServiceNode
from .network import OPERATOR_MESSAGES
from .team_memory import MAX_NOTE_BYTES, TeamMemory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True, help="Private directory for this service node")
    commands = parser.add_subparsers(dest="command", required=True)
    initialize = commands.add_parser("init", help="Create the local configuration and access keys")
    initialize.add_argument("--task-port", type=int, default=DEFAULT_TASK_PORT)
    initialize.add_argument("--network-pool", help="Unused private IPv4 /26 for this new Service Node")
    initialize.add_argument("--share-attempts", action="store_true", help="Enable scoped Agent Node receipt sharing on a new queue")
    commands.add_parser("start", help="Start the pinned task and memory services")
    commands.add_parser("check", help="Read the task queue and the Basic Memory project")
    commands.add_parser("stop", help="Stop services and retain task and memory volumes")
    commands.add_parser("enable-attempt-sharing", help="Prepare a stopped queue to share Agent Node receipts")
    commands.add_parser("enable-cloud-review", help="Prepare a stopped queue for scoped outside task reads")
    commands.add_parser("enable-cloud-proposals", help="Prepare scoped outside proposals on a stopped queue")
    add_worker = commands.add_parser("register-worker", help="Add a named worker to a stopped queue")
    add_worker.add_argument("--role", required=True)
    team = commands.add_parser("team-memory", help="Operate the separate shared vault")
    actions = team.add_subparsers(dest="memory_action", required=True)
    start = actions.add_parser("start", help="Start the read-only Basic Memory service")
    start.add_argument("--port", type=int, default=31302, help="Local port for the Team MCP upstream")
    actions.add_parser("status", help="Show the address and running state")
    actions.add_parser("stop", help="Stop the team library while keeping its notes")
    publish = actions.add_parser("publish", help="Publish an approved Markdown file")
    publish.add_argument("--title", required=True)
    publish.add_argument("file", type=Path)
    read = actions.add_parser("read", help="Read and verify a previously shared note")
    read.add_argument("reference")
    args = parser.parse_args()
    node = ServiceNode(args.state)
    try:
        if args.command == "init":
            result = node.initialize(args.task_port, share_attempts=args.share_attempts, network_pool=args.network_pool)
        elif args.command == "enable-attempt-sharing":
            result = node.enable_attempt_sharing()
        elif args.command == "enable-cloud-review":
            result = node.enable_cloud_review()
        elif args.command == "enable-cloud-proposals":
            result = node.enable_cloud_proposals()
        elif args.command == "register-worker":
            result = node.register_worker(args.role)
        elif args.command == "team-memory":
            memory = TeamMemory(node)
            if args.memory_action == "publish":
                with args.file.open("rb") as stream:
                    content = stream.read(MAX_NOTE_BYTES + 1)
                if len(content) > MAX_NOTE_BYTES:
                    raise ValueError("The approved note exceeds 12,000 bytes.")
                result = memory.publish(args.title, content.decode("utf-8"))
            elif args.memory_action == "start":
                result = memory.start(args.port)
            elif args.memory_action == "read":
                result = memory.read(args.reference)
            else:
                result = getattr(memory, args.memory_action)()
        else:
            result = getattr(node, args.command)()
    except (OSError, ValueError, SubprocessError) as error:
        parser.exit(1, f"Service Node: {OPERATOR_MESSAGES.get(str(error), error)}\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
