"""Validate the IDs shared by Team MCP, Service Node and Agent Node."""

import re


DEFAULT_WORKERS = ("worker-one", "worker-two")
WORKER_PATTERN = r"worker-[a-z0-9]+(?:-[a-z0-9]+)*"


def is_worker_role(value):
    return isinstance(value, str) and len(value) <= 32 and re.fullmatch(WORKER_PATTERN, value) is not None


def gateway_worker(role):
    if not is_worker_role(role):
        raise ValueError("scheduleRole")
    return "gateway-" + role


def display_worker(role):
    if isinstance(role, str) and role.startswith("gateway-"):
        role = role.removeprefix("gateway-")
    return role if is_worker_role(role) else None
