"""Serve approved instructions, skills and a team queue through a role-scoped MCP gateway."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from service_node.cloud_review import CLOUD_TASK_TOOL, register_cloud_review
from service_node.cloud_proposals import PROPOSAL_TOOL, register_proposal_submission
from service_node.github_evidence import register_github_evidence
from service_node.manager import CLOUD_PROPOSAL_ROLE, CLOUD_REVIEW_ROLE, TASK_ID, QueueGrants, ServiceNode
from service_node.overview import register_status
from service_node.shared_attempts import register_attempts
from .mcp_node import GATEWAY_VERSION, PROFILE_TOOLS, ROOT, checked_gateway, port_number, trusted_issuer
from .mcp_profile import MCPProfile, read_bytes
from .team_roles import gateway_worker, is_worker_role


CONFIG_FIELDS = {"gateway_binary", "service_state", "issuer", "audience", "jwks", "listen_port"}
OPTIONAL_FIELDS = {"team_memory_port", "metrics_port", "roles", "profile", "cloud_profile", "require_cloud_task_claim",
                   "allow_cloud_review_proposals", "require_cloud_submission_claim"}
QUEUE_READ = ("items_read", "notes_read")
QUEUE_WRITE = ("advance",)
TEAM_MEMORY_READ = ("bm_list", "bm_read", "bm_search")
TEAM_PROFILE_READ = (*PROFILE_TOOLS, "team_status_read", "github_checks_read")
TEAM_RECEIPT_READ = ("team_attempt_read", "team_attempt_metrics_read")
TEAM_RECEIPT_WRITE = ("team_attempt_submit",)
PRIVATE_JWK_FIELDS = {"d", "k", "p", "q", "dp", "dq", "qi", "oth"}


def role_path(role):
    return "/mcp/" + role


def gateway_roster(service, config):
    manifest = service.root / "api-tokens.json"
    if manifest.exists() or manifest.is_symlink():
        return service.queue_grants(config, check_all_keys=False)
    # Older separate gateways received only the selected legacy queue keys.
    return QueueGrants()


def role_route(role, service, config, profile, auth, memory_port=None, share_attempts=False, *,
               require_cloud_task_claim=False, allow_cloud_review_proposals=False, require_cloud_submission_claim=False):
    audience, issuer, jwks = auth
    project = json.dumps(config["project"])
    label = json.dumps(role)
    membership = f"jwt.project == {project} && jwt.role == {label} && jwt.sub == {label}"
    cloud = role == CLOUD_REVIEW_ROLE
    cloud_tools = (CLOUD_TASK_TOOL, PROPOSAL_TOOL) if allow_cloud_review_proposals else (CLOUD_TASK_TOOL,)
    if cloud and require_cloud_task_claim:
        pattern = json.dumps("^" + TASK_ID.pattern + "$")
        # The HTTP-level policy sees call arguments. MCP tool authorization sees only tool identity.
        membership += (
            f' && has(jwt.exp) && has(jwt.task_id) && type(jwt.task_id) == string && jwt.task_id.matches({pattern})'
            f' && has(mcp.methodName) && (mcp.methodName != "tools/call" || (has(mcp.tool.name)'
            f' && (!(mcp.tool.name in {json.dumps(cloud_tools)}) || (has(mcp.tool.arguments.task_id)'
            f' && mcp.tool.arguments.task_id == jwt.task_id))))'
        )
    if cloud and require_cloud_submission_claim:
        membership += (
            f' && (mcp.methodName != "tools/call" || mcp.tool.name != {json.dumps(PROPOSAL_TOOL)} ||'
            f' (has(jwt.submission_id) && type(jwt.submission_id) == string && jwt.submission_id.matches({pattern})'
            f' && has(mcp.tool.arguments.submission_id) && mcp.tool.arguments.submission_id == jwt.submission_id))'
        )
    queue_tools = QUEUE_READ if role == "viewer" else (*QUEUE_READ, *QUEUE_WRITE)
    profile_tools = (*PROFILE_TOOLS, *cloud_tools) if cloud else TEAM_PROFILE_READ
    native_role = role
    if share_attempts and not cloud:
        profile_tools = (*profile_tools, *TEAM_RECEIPT_READ)
        if is_worker_role(role):
            profile_tools = (*profile_tools, *TEAM_RECEIPT_WRITE)
            native_role = gateway_worker(role)
    tools = [f'mcp.tool.target == "profile" && mcp.tool.name in {json.dumps(profile_tools)}']
    targets = [{"name": "profile", "stdio": {
        "cmd": sys.executable, "args": ["-B", "-m", "model_server.team_mcp_node", "--profile-stdio", str(profile),
                                       "--status-state", str(service.root), "--status-role", role],
    }}]
    if cloud and allow_cloud_review_proposals:
        targets[0]["stdio"]["args"].append("--cloud-review-proposals")
    if not cloud:
        tools.append(f'mcp.tool.target == "tasks" && mcp.tool.name in {json.dumps(queue_tools)}')
        targets.append({"name": "tasks", "mcp": {"host": f"http://127.0.0.1:{config['task_port']}/mcp"},
                        "policies": {"backendAuth": {"key": {"value": {"file": str(service.root / (native_role + ".key"))}}}}})
    if memory_port is not None and not cloud:
        tools.append(f'mcp.tool.target == "memory" && mcp.tool.name in {json.dumps(TEAM_MEMORY_READ)}')
        targets.append({
            "name": "memory", "mcp": {"host": f"http://127.0.0.1:{memory_port}/mcp"},
            "policies": {"backendAuth": {"key": {"value": {"file": str(service.root / "team-memory.key")}}}},
        })
    return {
        "name": role, "gateways": ["team-mcp"], "matches": [{"path": {"exact": role_path(role)}}],
        "policies": {
            "jwtAuth": {"mode": "strict", "issuer": issuer, "audiences": [audience], "jwks": {"file": str(jwks)}},
            "authorization": {"rules": [membership]},
            "mcpAuthorization": {"rules": tools},
        },
        "backends": [{"mcp": {
            "dnsRebindingProtection": True, "statefulMode": "stateless", "prefixMode": "never",
            "targets": targets,
        }}],
    }


def load_settings(path):
    path = path.expanduser().absolute()
    info = json.loads(read_bytes(path.parent, (path.name,)))
    if not isinstance(info, dict) or set(info) - OPTIONAL_FIELDS != CONFIG_FIELDS:
        raise ValueError("Provide a Team MCP configuration, private queue credentials and public issuer keys.")
    for field in ("gateway_binary", "service_state", "issuer", "audience", "jwks", "profile", "cloud_profile"):
        if field in OPTIONAL_FIELDS and field not in info:
            continue
        if not isinstance(info[field], str) or not 1 <= len(info[field]) <= 4096:
            raise ValueError(f"Invalid Team MCP setting: {field}.")
    issuer = trusted_issuer(info["issuer"])
    audience = info["audience"]
    if not 1 <= len(audience) <= 256:
        raise ValueError("Provide the exact JWT audience for this Team MCP endpoint.")
    resolve = path.parent.joinpath
    service = ServiceNode(resolve(info["service_state"]))
    if service.root.is_symlink() or not service.root.is_dir() or service.root.stat().st_mode & 0o077:
        raise ValueError("Use a private directory for the queue credentials.")
    config = service.load()
    grants = gateway_roster(service, config)
    share_attempts = grants.sharing
    allowed = ["viewer", *grants.workers]
    roles = info.get("roles", list(allowed))
    if grants.cloud_review:
        allowed.append(CLOUD_REVIEW_ROLE)
    if (not isinstance(roles, list) or not roles or any(role not in allowed for role in roles)
            or len(set(roles)) != len(roles)):
        raise ValueError("Choose distinct roles registered on this Service Node.")
    native_roles = [gateway_worker(role) if share_attempts and is_worker_role(role) else role for role in roles]
    if len({service.read_key(role) for role in native_roles}) != len(roles):
        raise ValueError("Give each route its own queue credential.")
    listen_port = port_number(info["listen_port"])
    if listen_port == config["task_port"]:
        raise ValueError("Choose a separate Team MCP port.")
    memory_port = None
    if "team_memory_port" in info:
        memory_port = port_number(info["team_memory_port"])
        if memory_port in (listen_port, config["task_port"]):
            raise ValueError("Choose a separate Team Memory port.")
        service.read_key("team-memory")
    metrics_port = port_number(info["metrics_port"]) if "metrics_port" in info else 0
    if metrics_port in (listen_port, config["task_port"], memory_port):
        raise ValueError("Choose a separate local metrics port.")
    profiles = {}
    regular = [role for role in roles if role != CLOUD_REVIEW_ROLE]
    cloud = CLOUD_REVIEW_ROLE in roles
    require_task = info.get("require_cloud_task_claim", False)
    if type(require_task) is not bool or (require_task and not cloud):
        raise ValueError("Task-bound tokens require the cloud-reviewer route.")
    proposals = info.get("allow_cloud_review_proposals", False)
    if type(proposals) is not bool or (proposals and not (require_task and grants.cloud_proposals)):
        raise ValueError("Outside proposals require a task-bound route and the scoped Service Node grant.")
    require_submission = info.get("require_cloud_submission_claim", False)
    if type(require_submission) is not bool or (require_submission and not proposals):
        raise ValueError("Signed report IDs require an enabled outside proposal route.")
    if proposals:
        service.read_key(CLOUD_PROPOSAL_ROLE)
    if regular:
        if "profile" not in info:
            raise ValueError("Provide the approved profile for the regular Team MCP roles.")
        profiles["profile"] = resolve(info["profile"]).resolve(strict=True)
    if cloud:
        if "cloud_profile" not in info:
            raise ValueError("Provide the separate approved profile for cloud review.")
        profiles["cloud_review_profile"] = resolve(info["cloud_profile"]).resolve(strict=True)
        if profiles["cloud_review_profile"] == profiles.get("profile"):
            raise ValueError("Use different approved profiles for team work and for external review.")
    identities = {key: MCPProfile.load(directory).identity() for key, directory in profiles.items()}
    if cloud and identities["cloud_review_profile"]["role"] != CLOUD_REVIEW_ROLE:
        raise ValueError("The external review profile must declare the cloud-reviewer role.")
    jwks = resolve(info["jwks"]).resolve(strict=True)
    public = json.loads(read_bytes(jwks.parent, (jwks.name,)))
    keys = public.get("keys") if isinstance(public, dict) else None
    if (not isinstance(keys, list) or not keys
            or any(not isinstance(key, dict) or PRIVATE_JWK_FIELDS.intersection(key) for key in keys)):
        raise ValueError("Supply a JWKS file with public verification keys.")
    cfg = {
        "config": {"adminAddr": "127.0.0.1:0", "readinessAddr": "127.0.0.1:0", "statsAddr": f"127.0.0.1:{metrics_port}"},
        "gateways": {"team-mcp": {"bindAddress": "127.0.0.1", "port": listen_port}},
        "routes": [role_route(role, service, config,
                             profiles["cloud_review_profile" if role == CLOUD_REVIEW_ROLE else "profile"],
                             (audience, issuer, jwks), memory_port, share_attempts,
                             require_cloud_task_claim=require_task, allow_cloud_review_proposals=proposals,
                             require_cloud_submission_claim=require_submission)
                   for role in roles],
    }
    report = {"gateway_version": GATEWAY_VERSION, "project": config["project"], **identities,
              "endpoints": {role: f"http://127.0.0.1:{listen_port}{role_path(role)}" for role in roles}}
    if regular:
        report["status_tool"] = "team_status_read"
    if cloud:
        report["cloud_task_claim_required"] = require_task
        report["cloud_review_proposals"] = proposals
        report["cloud_submission_claim_required"] = require_submission
    if memory_port is not None and regular:
        report["team_memory"] = {"tools": list(TEAM_MEMORY_READ), "port": memory_port}
    if metrics_port:
        report["metrics"] = {"url": f"http://127.0.0.1:{metrics_port}/metrics", "source": "agentgateway"}
    if share_attempts and regular:
        report["attempt_sharing"] = {"reader": "team_attempt_read", "writer": "team_attempt_submit",
                                     "metrics": "team_attempt_metrics_read"}
    return checked_gateway(resolve(info["gateway_binary"]).resolve(strict=True)), cfg, report


def serve_profile(path, state=None, role=None, *, cloud_proposals=False):
    from mcp.server import MCPServer

    server = MCPServer("Robot-System team instructions and skills")
    profile = MCPProfile.load(path)
    if role == CLOUD_REVIEW_ROLE and profile.role != CLOUD_REVIEW_ROLE:
        raise ValueError("The external review profile must declare the cloud-reviewer role.")
    profile.register(server)
    if state is not None and role is not None:
        service = ServiceNode(state)
        grants = gateway_roster(service, service.load())
        if role == CLOUD_REVIEW_ROLE:
            if not grants.cloud_review:
                raise ValueError("Enable outside task review on this Service Node first.")
            register_cloud_review(server, service)
            if cloud_proposals:
                if not grants.cloud_proposals:
                    raise ValueError("Enable outside review proposals on this Service Node first.")
                register_proposal_submission(server, service)
        else:
            if role != "viewer" and role not in grants.workers:
                raise ValueError("Choose a role registered on this Service Node.")
            native_role = gateway_worker(role) if grants.sharing and is_worker_role(role) else role
            register_status(server, service, native_role)
            register_github_evidence(server, service)
            if grants.sharing:
                register_attempts(server, service, role)
    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path, nargs="?")
    parser.add_argument("--check", action="store_true", help="Validate configuration and list role URLs")
    parser.add_argument("--profile-stdio", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--status-state", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--status-role", help=argparse.SUPPRESS)
    parser.add_argument("--cloud-review-proposals", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        if args.profile_stdio is not None and args.settings is None:
            if (args.status_state is None) != (args.status_role is None):
                raise ValueError("Team status requires a queue state and role.")
            if args.cloud_review_proposals and args.status_role != CLOUD_REVIEW_ROLE:
                raise ValueError("Outside proposals require the cloud-reviewer route.")
            return serve_profile(args.profile_stdio, args.status_state, args.status_role,
                                 cloud_proposals=args.cloud_review_proposals)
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
