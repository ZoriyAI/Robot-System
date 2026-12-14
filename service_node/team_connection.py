"""Read-only verification of an Agent Node's Team MCP connection."""

from datetime import datetime, timezone
from hashlib import sha256
from time import monotonic

from model_server.mcp_profile import MAX_DOCUMENT, MAX_SKILLS, positive_revision, profile_id
from model_server.team_mcp_node import QUEUE_READ, QUEUE_WRITE, TEAM_MEMORY_READ, TEAM_PROFILE_READ, TEAM_RECEIPT_READ, TEAM_RECEIPT_WRITE
from .agent_node import TEAM_WORKER_TOOLS, team_call, tool_names
from .manager import QueueUnavailable
from .overview import FULL_TASK_ID
from .shared_attempts import DIGEST


TIMEOUT = 5
VIEWER_TOOLS = frozenset(("items_read", "cluster_instructions", "skills_list", "skills_read"))
VIEWER_CATALOG = frozenset((*QUEUE_READ, *TEAM_MEMORY_READ, *TEAM_PROFILE_READ, *TEAM_RECEIPT_READ))
WORKER_CATALOG = VIEWER_CATALOG.union(QUEUE_WRITE, TEAM_RECEIPT_WRITE)
ADVERTISED_TOOLS = {
    "memory": {"bm_list", "bm_read", "bm_search"},
    "github": {"github_checks_read"},
    "receipts": {"team_attempt_read"},
    "metrics": {"team_attempt_metrics_read"},
}


def observe(check, *args, **kwargs):
    try:
        return "verified", check(*args, **kwargs)
    except QueueUnavailable:
        return "unavailable", None
    except ValueError as error:
        return {
            "agentNodeCredential": "denied",
            "catalog_scope": "wrong_scope",
            "task_unverified": "task_unverified",
        }.get(str(error), "invalid"), None


def role_catalog(endpoint, token, *, viewer):
    tools = tool_names(endpoint, token, timeout=TIMEOUT)
    required, allowed = (VIEWER_TOOLS, VIEWER_CATALOG) if viewer else (TEAM_WORKER_TOOLS, WORKER_CATALOG)
    if not required <= tools <= allowed:
        raise ValueError("catalog_scope")
    return tools


def read_queue(endpoint, token, task_id):
    selector = {"select": "get", "itemId": task_id} if task_id else {"select": "list", "limit": 1}
    try:
        response = team_call(endpoint, token, "items_read", selector, timeout=TIMEOUT)
    except QueueUnavailable:
        raise
    except ValueError as error:
        if not task_id or str(error) == "agentNodeCredential":
            raise
        raise ValueError("task_unverified") from None
    data = response.get("data")
    if task_id:
        if response.get("ok") is not True or not isinstance(data, dict) or data.get("id") != task_id:
            raise ValueError("task_unverified")
    elif (response.get("ok") is not True or not isinstance(data, dict)
          or not isinstance(data.get("items"), list) or len(data["items"]) > 1):
        raise ValueError("queue_response")


def identity(document):
    digest = document.get("profile_sha256")
    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
        raise ValueError("profile_digest")
    return (profile_id(document.get("project")), profile_id(document.get("role")),
            positive_revision(document.get("profile_revision")), digest)


def content_hash(document):
    body = document.get("markdown")
    if not isinstance(body, str) or not body:
        raise ValueError("profile_content")
    try:
        raw = body.encode("utf-8")
    except UnicodeError:
        raise ValueError("profile_content") from None
    digest = sha256(raw).hexdigest()
    if len(raw) > MAX_DOCUMENT or digest != document.get("sha256"):
        raise ValueError("profile_content")
    return digest


def read_instructions(endpoint, token):
    document = team_call(endpoint, token, "cluster_instructions", {}, timeout=TIMEOUT)
    return identity(document), content_hash(document)


def read_skill(endpoint, token, instruction_identity):
    registry = team_call(endpoint, token, "skills_list", {}, timeout=TIMEOUT)
    skills = registry.get("skills")
    if identity(registry) != instruction_identity or not isinstance(skills, list) or len(skills) > MAX_SKILLS:
        raise ValueError("skill_registry")
    if not skills:
        return None
    if any(not isinstance(skill, dict) for skill in skills):
        raise ValueError("skill_registry")
    entry = next((skill for skill in skills if skill.get("name") == "robot-system-agent"), skills[0])
    name, revision = profile_id(entry.get("name")), positive_revision(entry.get("revision"))
    document = team_call(endpoint, token, "skills_read", {"name": name, "revision": revision}, timeout=TIMEOUT)
    if (identity(document) != instruction_identity or document.get("name") != name
            or type(document.get("revision")) is not int or document["revision"] != revision
            or content_hash(document) != entry.get("sha256")):
        raise ValueError("skill_response")
    return {"name": name, "revision": revision, "sha256": document["sha256"]}


def check_team_connection(settings, task_id=None):
    if task_id is not None and (not isinstance(task_id, str) or not FULL_TASK_ID.fullmatch(task_id)):
        raise ValueError("teamCheckTaskId")
    started = monotonic()
    base = settings["team_url"] + "/mcp/"
    profile = {"instructions": "skipped", "skill": "skipped"}
    advertised = None
    roles = []
    for role, token, viewer in ((settings["role"], settings["worker_token"], False),
                               ("viewer", settings["viewer_token"], True)):
        endpoint = base + role
        catalog, tools = observe(role_catalog, endpoint, token, viewer=viewer)
        queue = "skipped"
        if catalog == "verified":
            queue, _ = observe(read_queue, endpoint, token, task_id)
            if viewer:
                advertised = {name: required <= tools for name, required in ADVERTISED_TOOLS.items()}
                profile["instructions"], instructions = observe(read_instructions, endpoint, token)
                if instructions is not None:
                    profile["instructions_sha256"] = instructions[1]
                    profile["skill"], skill = observe(read_skill, endpoint, token, instructions[0])
                    if skill is not None:
                        profile["verified_skill"] = skill
                    elif profile["skill"] == "verified":
                        profile["skill"] = "empty"
        roles.append({"role": role, "catalog": catalog, "queue": queue})
    ready = (all(entry["catalog"] == entry["queue"] == "verified" for entry in roles)
             and profile["instructions"] == "verified" and profile["skill"] in ("verified", "empty"))
    return {"ready": ready, "roles": roles, "profile": profile, "advertised": advertised, "task_id": task_id,
            "checked_at": datetime.now(timezone.utc).isoformat(), "elapsed_ms": round((monotonic() - started) * 1000)}
