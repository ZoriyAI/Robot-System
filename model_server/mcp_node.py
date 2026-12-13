"""Run the authenticated, loopback MCP Node mode without starting a model."""

import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

from .mcp_profile import MCPProfile, read_bytes


GATEWAY_VERSION = "1.8.1"
GATEWAY_SHA256 = "69ed119d794b772eaeab84e7384043a8557c3b336c7a1988284ad682549bb191"
GATEWAY_DOWNLOAD = (
    f"https://github.com/agentgateway/agentgateway/releases/download/v{GATEWAY_VERSION}/agentgateway-linux-amd64"
)
ROOT = Path(__file__).resolve().parents[1]
PROFILE_TOOLS = ("cluster_instructions", "skills_list", "skills_read")
MAIN_TOOLS = ("cluster_status", "check_context", "model_availability")


def port_number(port):
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Choose a port between 1024 and 65535.")
    return port


def trusted_issuer(value):
    parts = urlsplit(value)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError("The token issuer must be an HTTPS identity without credentials or a query.")
    return value


def checked_gateway(path):
    with path.open("rb") as source:
        if file_digest(source, "sha256").hexdigest() != GATEWAY_SHA256:
            raise ValueError(f"Use the verified agentgateway {GATEWAY_VERSION} Linux x86-64 executable.")
    if not os.access(path, os.X_OK):
        raise ValueError("The verified gateway file needs execute permission.")
    return path


def gateway_config(profile, profile_directory, main_port, status_key, listen_port, issuer, audience, jwks):
    if port_number(main_port) == port_number(listen_port):
        raise ValueError("Choose a separate MCP Node port.")
    if not isinstance(audience, str) or not audience or len(audience) > 256:
        raise ValueError("Supply the audience issued for this MCP Node.")
    member = f"jwt.project == {json.dumps(profile.project)} && jwt.role == {json.dumps(profile.role)}"
    return {
        "config": {name: "127.0.0.1:0" for name in ("adminAddr", "readinessAddr", "statsAddr")},
        "gateways": {"mcp-node": {"bindAddress": "127.0.0.1", "port": listen_port}},
        "mcp": {
            "gateways": ["mcp-node"],
            "targets": [{"name": "robot-system", "stdio": {
                "cmd": sys.executable,
                "args": ["-B", "-m", "model_server.cluster_mcp", "--port", str(main_port),
                         "--status-key-file", str(status_key), "--profile", str(profile_directory)]
            }}],
            "policies": {
                "jwtAuth": {"mode": "strict", "issuer": trusted_issuer(issuer), "audiences": [audience],
                            "jwks": {"file": str(jwks)}},
                "mcpAuthorization": {"rules": [
                    f"{member} && mcp.tool.name in {json.dumps(PROFILE_TOOLS)}",
                    f"{member} && jwt.cluster_read == true && mcp.tool.name in {json.dumps(MAIN_TOOLS)}"
                ]}
            }
        }
    }


def load_node(configuration):
    configuration = configuration.resolve(strict=True)
    value = json.loads(read_bytes(configuration.parent, (configuration.name,)))
    fields = {"gateway_binary", "profile", "main_port", "main_status_key", "issuer", "audience", "jwks", "port"}
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Supply the MCP Node settings with its profile and trust configuration.")
    for field in ("gateway_binary", "profile", "main_status_key", "jwks", "issuer"):
        if not isinstance(value[field], str) or not value[field]:
            raise ValueError(f"Supply a value for {field}.")
    resolve = configuration.parent.joinpath
    profile_dir = resolve(value["profile"]).resolve(strict=True)
    profile = MCPProfile.load(profile_dir)
    status_key = resolve(value["main_status_key"])
    if status_key.is_symlink() or not status_key.is_file() or status_key.stat().st_mode & 0o077:
        raise ValueError("Use a private file for Main's separate read-only status credential.")
    jwks = resolve(value["jwks"]).resolve(strict=True)
    jwk_set = json.loads(read_bytes(jwks.parent, (jwks.name,)))
    keys = jwk_set.get("keys") if isinstance(jwk_set, dict) else None
    if not isinstance(keys, list) or not keys or any(not isinstance(k, dict) or "d" in k or "k" in k for k in keys):
        raise ValueError("Use a JWKS with public verification keys only.")
    cfg = gateway_config(profile, profile_dir, value["main_port"], status_key, value["port"],
                         value["issuer"], value["audience"], jwks)
    return checked_gateway(resolve(value["gateway_binary"]).resolve(strict=True)), cfg, profile.identity()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path, help="Path to the operator's MCP Node settings JSON")
    parser.add_argument("--check", action="store_true", help="Validate settings with the gateway executable")
    args = parser.parse_args()
    try:
        binary, config, profile = load_node(args.settings)
        command = [str(binary), "--config", json.dumps(config)]
        if args.check:
            subprocess.run([*command, "--validate-only"], cwd=ROOT, check=True)
            print(json.dumps({"profile": profile, "gateway_version": GATEWAY_VERSION}))
            return
        os.chdir(ROOT)
        os.execv(binary, command)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"MCP Node failed: {error}\n")


if __name__ == "__main__":
    main()
