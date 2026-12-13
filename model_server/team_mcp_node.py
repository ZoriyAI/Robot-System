"""Serve approved instructions, skills and a team queue through a role-scoped MCP gateway."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from service_node.manager import ServiceNode
from .mcp_node import GATEWAY_VERSION, PROFILE_TOOLS, ROOT, checked_gateway, port_number, trusted_issuer
from .mcp_profile import MCPProfile, read_bytes


ROLES = ("viewer", "worker-one", "worker-two")
CONFIG_FIELDS = {"gateway_binary", "service_state", "profile", "issuer", "audience", "jwks", "listen_port", "roles"}
QUEUE_READ = ("items_read", "notes_read")
QUEUE_WRITE = ("advance",)
PRIVATE_JWK_FIELDS = {"d", "k", "p", "q", "dp", "dq", "qi", "oth"}


def role_path(role):
    return "/mcp/" + role


def role_route(role, service, config, profile, auth):
    audience, issuer, jwks = auth
    project = json.dumps(config["project"])
    label = json.dumps(role)
    membership = f"jwt.project == {project} && jwt.role == {label} && jwt.sub == {label}"
    queue_tools = QUEUE_READ if role == "viewer" else (*QUEUE_READ, *QUEUE_WRITE)
    return {
        "name": role, "gateways": ["team-mcp"], "matches": [{"path": {"exact": role_path(role)}}],
        "policies": {
            "jwtAuth": {"mode": "strict", "issuer": issuer, "audiences": [audience], "jwks": {"file": str(jwks)}},
            "authorization": {"rules": [membership]},
            "mcpAuthorization": {"rules": [
                f'mcp.tool.target == "profile" && mcp.tool.name in {json.dumps(PROFILE_TOOLS)}',
                f'mcp.tool.target == "tasks" && mcp.tool.name in {json.dumps(queue_tools)}',
            ]},
        },
        "backends": [{"mcp": {
            "dnsRebindingProtection": True, "statefulMode": "stateless", "prefixMode": "never",
            "targets": [
                {"name": "profile", "stdio": {
                    "cmd": sys.executable, "args": ["-B", "-m", "model_server.team_mcp_node", "--profile-stdio", str(profile)],
                }},
                {"name": "tasks", "mcp": {"host": f"http://127.0.0.1:{config['task_port']}/mcp"},
                 "policies": {"backendAuth": {"key": {"value": {"file": str(service.root / (role + ".key"))}}}}},
            ],
        }}],
    }


def load_settings(path):
    path = path.expanduser().absolute()
    info = json.loads(read_bytes(path.parent, (path.name,)))
    if not isinstance(info, dict) or set(info) != CONFIG_FIELDS:
        raise ValueError("Provide a Team MCP configuration, private queue credentials and public issuer keys.")
    for field in ("gateway_binary", "service_state", "profile", "issuer", "audience", "jwks"):
        if not isinstance(info[field], str) or not 1 <= len(info[field]) <= 4096:
            raise ValueError(f"Invalid Team MCP setting: {field}.")
    roles = info["roles"]
    if (not isinstance(roles, list) or not roles or any(role not in ROLES for role in roles)
            or len(set(roles)) != len(roles)):
        raise ValueError("Choose distinct viewer, worker-one or worker-two roles.")
    issuer = trusted_issuer(info["issuer"])
    audience = info["audience"]
    if not 1 <= len(audience) <= 256:
        raise ValueError("Provide the exact JWT audience for this Team MCP endpoint.")
    resolve = path.parent.joinpath
    service = ServiceNode(resolve(info["service_state"]))
    if service.root.is_symlink() or not service.root.is_dir() or service.root.stat().st_mode & 0o077:
        raise ValueError("Use a private directory for the queue credentials.")
    config = service.load()
    if len({service.read_key(role) for role in roles}) != len(roles):
        raise ValueError("Give each route its own queue credential.")
    listen_port = port_number(info["listen_port"])
    if listen_port == config["task_port"]:
        raise ValueError("Choose a separate Team MCP port.")
    profile_dir = resolve(info["profile"]).resolve(strict=True)
    approved = MCPProfile.load(profile_dir)
    jwks = resolve(info["jwks"]).resolve(strict=True)
    public = json.loads(read_bytes(jwks.parent, (jwks.name,)))
    keys = public.get("keys") if isinstance(public, dict) else None
    if (not isinstance(keys, list) or not keys
            or any(not isinstance(key, dict) or PRIVATE_JWK_FIELDS.intersection(key) for key in keys)):
        raise ValueError("Supply a JWKS file with public verification keys.")
    cfg = {
        "config": {key: "127.0.0.1:0" for key in ("adminAddr", "readinessAddr", "statsAddr")},
        "gateways": {"team-mcp": {"bindAddress": "127.0.0.1", "port": listen_port}},
        "routes": [role_route(role, service, config, profile_dir, (audience, issuer, jwks)) for role in roles],
    }
    report = {"gateway_version": GATEWAY_VERSION, "project": config["project"], "profile": approved.identity(),
              "endpoints": {role: f"http://127.0.0.1:{listen_port}{role_path(role)}" for role in roles}}
    return checked_gateway(resolve(info["gateway_binary"]).resolve(strict=True)), cfg, report


def serve_profile(path):
    from mcp.server import MCPServer

    server = MCPServer("Robot-System team instructions and skills")
    MCPProfile.load(path).register(server)
    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path, nargs="?")
    parser.add_argument("--check", action="store_true", help="Validate configuration and list role URLs")
    parser.add_argument("--profile-stdio", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.profile_stdio is not None and args.settings is None:
            return serve_profile(args.profile_stdio)
        if args.settings is None or args.profile_stdio is not None:
            raise ValueError("Provide the Team MCP configuration path.")
        binary, config, report = load_settings(args.settings)
        command = [str(binary), "--config", json.dumps(config)]
        if args.check:
            subprocess.run([*command, "--validate-only"], cwd=ROOT, check=True)
            print(json.dumps(report))
        else:
            os.chdir(ROOT)
            os.execv(binary, command)
    except (ImportError, OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Team MCP: {error}\n")


if __name__ == "__main__":
    main()
