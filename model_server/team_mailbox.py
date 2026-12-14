"""Provision AgentsAgora and serve its direct-message tools through agentgateway."""

import argparse
from base64 import urlsafe_b64encode
from datetime import datetime, timedelta, timezone
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import subprocess

from .mcp_node import checked_gateway, port_number


AGORA_VERSION = "0.1.0"
AGORA_SHA256 = "6394ad59cc1701ac8f31fcf80c002b9b521a2dc42c710a977296608f68f2e035"
ISSUER = "https://robot-system.invalid/team-mail"
AUDIENCE = "robot-system-team-mail"
NAME = re.compile(r"[a-z][a-z0-9-]{0,31}")
TOOLS = ("inbox", "receipts", "send")
ARGUMENTS = {
    "inbox": ("channel", "since", "limit", "since_time", "from", "thread"),
    "receipts": ("id",),
    "send": ("channel", "to", "text", "reply_to"),
}


def private_write(path, value):
    with open(path, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as output:
        output.write(value)


def write_json(path, value):
    private_write(path, json.dumps(value, indent=2) + "\n")


def validated_roster(project, members, backend_port, gateway_port):
    if not NAME.fullmatch(project):
        raise ValueError("Use a lowercase project ID of at most 32 characters.")
    if not 2 <= len(members) <= 32 or len(set(members)) != len(members):
        raise ValueError("Choose between 2 and 32 distinct mailbox members.")
    if any(not NAME.fullmatch(member) or member in {"all", "viewer", "server", "system"} for member in members):
        raise ValueError("Use lowercase mailbox names of at most 32 characters and avoid reserved names.")
    if port_number(backend_port) == port_number(gateway_port):
        raise ValueError("Choose separate mailbox and gateway ports.")


def verified_agora(path):
    with path.open("rb") as binary:
        if file_digest(binary, "sha256").hexdigest() != AGORA_SHA256 or not os.access(path, os.X_OK):
            raise ValueError(f"Use the verified AgentsAgora {AGORA_VERSION} Linux x86-64 executable.")
    return path


def agora_env(state):
    return {
        **os.environ,
        "AGENTSAGORA_CONFIG_DIR": str(state / "agora"),
        "AGENTSAGORA_STATE_DIR": str(state / "messages"),
        "A2_NO_AUTOUPDATE": "1",
    }


def call_policy(peers):
    rules = []
    for tool, keys in ARGUMENTS.items():
        rule = f'mcp.tool.name == "{tool}" && mcp.tool.arguments.all(key, key in {json.dumps(keys)})'
        if tool != "receipts":
            rule += ' && mcp.tool.arguments.channel == "team"'
        if tool == "send":
            rule += f" && mcp.tool.arguments.to in {json.dumps(peers)}"
        rules.append(f"({rule})")
    return '(has(mcp.methodName) && (mcp.methodName != "tools/call" || (' + " || ".join(rules) + ")))"


def gateway_config(state, settings):
    routes = []
    for member in settings["members"]:
        label = json.dumps(member)
        project = json.dumps(settings["project"])
        peers = [peer for peer in settings["members"] if peer != member]
        identity = f"jwt.project == {project} && jwt.sub == {label} && jwt.role == {label} && has(jwt.exp)"
        routes.append({
            "name": member,
            "gateways": ["team-mail"],
            "matches": [{"path": {"exact": f"/mcp/{member}"}}],
            "policies": {
                "jwtAuth": {"mode": "strict", "issuer": ISSUER, "audiences": [AUDIENCE],
                            "jwks": {"file": str(state / "jwks.json")}},
                "authorization": {"rules": [identity + " && " + call_policy(peers)]},
                "mcpAuthorization": {"rules": [f'mcp.tool.target == "mailbox" && mcp.tool.name in {json.dumps(TOOLS)}']},
            },
            "backends": [{"mcp": {
                "statefulMode": "stateless", "prefixMode": "never", "dnsRebindingProtection": True,
                "targets": [{"name": "mailbox", "mcp": {"host": f"https://127.0.0.1:{settings['backend_port']}/mcp"},
                             "policies": {
                                 "backendTLS": {"root": str(state / "agora" / "tls" / "ca.pem")},
                                 "backendAuth": {"key": {"value": {"file": str(state / "upstream-keys" / member)}}},
                             }}],
            }}],
        })
    return {
        "config": {name: "127.0.0.1:0" for name in ("adminAddr", "readinessAddr", "statsAddr")},
        "gateways": {"team-mail": {"bindAddress": "127.0.0.1", "port": settings["gateway_port"]}},
        "routes": routes,
    }


def create_issuer(state):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    raw = key.public_key().public_bytes_raw()
    public_key = urlsafe_b64encode(raw).decode().rstrip("=")
    private_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption())
    private_write(state / "issuer.pem", private_pem.decode())
    write_json(state / "jwks.json", {"keys": [
        {"kty": "OKP", "crv": "Ed25519", "x": public_key, "kid": "team-mail", "alg": "EdDSA", "use": "sig"}
    ]})


def provision(state, args):
    members = sorted(args.member)
    validated_roster(args.project, members, args.backend_port, args.gateway_port)
    vendor = verified_agora(args.agora.resolve(strict=True))
    gateway = checked_gateway(args.agentgateway.resolve(strict=True))
    state.mkdir(mode=0o700)
    for folder in ("agora", "messages", "upstream-keys", "empty-dist"):
        (state / folder).mkdir(mode=0o700)
    write_json(state / "agora" / "members.json", {"members": {member: ["team"] for member in members}})
    private_write(state / "agora" / "general-deny.txt", "private-mail-only\n")
    env = agora_env(state)
    subprocess.run([vendor, "tls", "init", "--hosts", "127.0.0.1"], env=env,
                   stdout=subprocess.DEVNULL, check=True, timeout=15)
    for member in members:
        subprocess.run([vendor, "token", "new", "--out", state / "upstream-keys" / member, member],
                       env=env, stdout=subprocess.DEVNULL, check=True, timeout=15)
    create_issuer(state)
    settings = {"agora": str(vendor), "agentgateway": str(gateway), "project": args.project,
                "members": members, "backend_port": args.backend_port, "gateway_port": args.gateway_port}
    write_json(state / "gateway.json", gateway_config(state, settings))
    subprocess.run([gateway, "--file", state / "gateway.json", "--validate-only"], check=True, timeout=15)
    write_json(state / "settings.json", settings)
    show_endpoints(settings)


def show_endpoints(settings):
    port = settings["gateway_port"]
    print(json.dumps({"project": settings["project"], "tools": TOOLS, "endpoints": {
        member: f"http://127.0.0.1:{port}/mcp/{member}" for member in settings["members"]
    }}))


def call_local(settings, args):
    from service_node.agent_node import team_call

    if args.member not in settings["members"]:
        raise ValueError("Choose a member registered in this mailbox.")
    arguments = json.loads(args.arguments)
    if not isinstance(arguments, dict):
        raise ValueError("Supply the tool arguments as a JSON object.")
    endpoint = f"http://127.0.0.1:{settings['gateway_port']}/mcp/{args.member}"
    token = args.token_file.read_text().strip()
    result = team_call(endpoint, token, args.tool, arguments)
    print(json.dumps(result, ensure_ascii=False))


def issue(state, settings, args):
    import jwt

    if args.member not in settings["members"]:
        raise ValueError("Choose a member registered in this mailbox.")
    if not 1 <= args.hours <= 168:
        raise ValueError("Set token lifetime from 1 to 168 hours.")
    now = datetime.now(timezone.utc)
    end = now + timedelta(hours=args.hours)
    token = jwt.encode({"iss": ISSUER, "aud": AUDIENCE, "sub": args.member, "role": args.member,
                        "project": settings["project"], "iat": now, "exp": end},
                       (state / "issuer.pem").read_text(), algorithm="EdDSA", headers={"kid": "team-mail"})
    private_write(args.out, token + "\n")
    print(json.dumps({"member": args.member, "expires_at": end.isoformat(), "credential_file": str(args.out)}))


def start(state, settings, part):
    if part == "gateway":
        binary = checked_gateway(Path(settings["agentgateway"]))
        os.execv(binary, [str(binary), "--file", str(state / "gateway.json")])
    binary = verified_agora(Path(settings["agora"]))
    os.execve(binary, [
        str(binary), "serve", "--addr", f"127.0.0.1:{settings['backend_port']}",
        "--allow", "127.0.0.1/32", "--general-deny", str(state / "agora" / "general-deny.txt"),
        "--dist-dir", str(state / "empty-dist"), "--view-local", "off", "--undelivered-after", "0", "--no-self-update",
    ], agora_env(state))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path, help="Private persistent mailbox directory")
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init", help="Initialize a new mailbox directory")
    init.add_argument("--project", required=True)
    init.add_argument("--member", action="append", required=True)
    init.add_argument("--agora", required=True, type=Path)
    init.add_argument("--agentgateway", required=True, type=Path)
    init.add_argument("--backend-port", required=True, type=int)
    init.add_argument("--gateway-port", required=True, type=int)
    commands.add_parser("endpoints", help="Show member URLs and tools")
    commands.add_parser("backend", help="Start AgentsAgora on loopback")
    commands.add_parser("gateway", help="Start the role-scoped MCP gateway on loopback")
    token = commands.add_parser("issue", help="Write a member's bearer token to a new private file")
    token.add_argument("member")
    token.add_argument("--hours", type=int, default=24)
    token.add_argument("--out", type=Path, required=True)
    client = commands.add_parser("call", help="Call a tool on the running local mailbox")
    client.add_argument("member")
    client.add_argument("--token-file", type=Path, required=True)
    client.add_argument("tool", choices=TOOLS)
    client.add_argument("arguments", help="Tool arguments as JSON")
    args = parser.parse_args()
    os.umask(0o077)
    state = args.state.resolve()
    try:
        if args.action == "init":
            return provision(state, args)
        settings = json.loads((state / "settings.json").read_text())
        if args.action == "endpoints":
            return show_endpoints(settings)
        if args.action == "issue":
            return issue(state, settings, args)
        if args.action == "call":
            return call_local(settings, args)
        return start(state, settings, args.action)
    except (ImportError, OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Team Mail MCP: {error}\n")


if __name__ == "__main__":
    main()
