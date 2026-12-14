"""Configure an OpenCode worker with one Team MCP identity and a Main model."""

import argparse
from base64 import urlsafe_b64decode
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory, mkstemp
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from model_server.cluster_enrollment import save_config
from model_server.team_roles import WORKER_PATTERN, is_worker_role
from .manager import QueueUnavailable, ServiceNode, TRANSIENT_QUEUE_HTTP
from .shared_attempts import OUTCOMES, receipt_key, timestamp
from .worker import AdapterCleanupError, TaskWorker, worker_lock


ROOT = Path(__file__).resolve().parents[1]
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MODEL_ID = re.compile(r"[a-zA-Z0-9_.-]{1,128}")
ROLE_TOKEN = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
PROJECT = re.compile(r"robot-service-[a-f0-9]{12}")
CAPACITY_STATES = ("ready", "busy", "unavailable", "legacy", "access_denied", "unknown")
PROFILE_FIELDS = ("binary", "main_url", "model", "main_key", "team_url", "worker_token", "viewer_token", "context", "dispatch")
TEAM_FIELDS = ("team_url", "worker_token", "viewer_token")
TEAM_WORKER_TOOLS = frozenset(("items_read", "advance"))
TEAM_VIEWER_WRITES = frozenset(("advance", "items_write", "notes_write", "team_attempt_submit"))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def response_json(request, *, failure, timeout=10, allow_missing=False, queue=False):
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ValueError
            if response.headers.get_content_type() == "text/event-stream":
                raw = next(line[5:].strip() for line in raw.splitlines() if line.startswith(b"data:") and b'"id"' in line)
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError
            return result
    except HTTPError as error:
        if error.code == 404 and allow_missing:
            return None
        if error.code in (401, 403):
            raise ValueError("agentNodeCredential") from None
        if queue and error.code in TRANSIENT_QUEUE_HTTP:
            raise QueueUnavailable(failure) from None
        raise ValueError(failure) from None
    except (URLError, TimeoutError, ConnectionError):
        if queue:
            raise QueueUnavailable(failure) from None
        raise ValueError(failure) from None
    except (OSError, UnicodeError, StopIteration, ValueError):
        raise ValueError(failure) from None


def local_endpoint(value, path_prefix):
    if not isinstance(value, str) or len(value) > 100:
        raise ValueError("agentNodeAddress")
    match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})" + path_prefix, value)
    if not match or not 1024 <= int(match[1]) <= 65535:
        raise ValueError("agentNodeAddress")
    return value


def role_project(token, role):
    if not isinstance(token, str) or len(token) > 8192 or not ROLE_TOKEN.fullmatch(token):
        raise ValueError("agentNodeCredential")
    try:
        payload = token.split(".")[1]
        identity = json.loads(urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        project = identity["project"]
        if (identity.get("role") != role or identity.get("sub") != role
                or not isinstance(project, str) or not PROJECT.fullmatch(project)):
            raise ValueError
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise ValueError("agentNodeCredential") from None
    # This only reads configuration metadata. Team MCP validates the signed token.
    return project


def binary_location(path):
    if not isinstance(path, str) or not re.fullmatch(r"/[^\x00-\x1f\x7f]{1,1023}", path):
        raise ValueError("agentNodeBinary")
    return path


def trusted_binary(path):
    path = binary_location(path)
    try:
        executable = Path(path).resolve(strict=True)
        info = executable.stat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid not in (0, os.getuid())
                or info.st_mode & 0o022 or not os.access(executable, os.X_OK)):
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        raise ValueError("agentNodeBinary") from None
    return str(executable)


def isolated_environment(directory):
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL", "TZ") if key in os.environ}
    env["DO_NOT_TRACK"] = "1"
    for key in ("DATA", "CONFIG", "STATE", "CACHE"):
        env[f"XDG_{key}_HOME"] = str(directory / key.lower())
    return env


def opencode_version(binary):
    with TemporaryDirectory(prefix="robot-agent-version-") as temp:
        directory = Path(temp)
        try:
            result = subprocess.run([binary, "--version"], cwd=directory, env=isolated_environment(directory),
                                    timeout=8, check=True, capture_output=True, text=True)
        except (OSError, subprocess.SubprocessError):
            raise ValueError("agentNodeBinary") from None
    version = re.fullmatch(r"(?:opencode v)?(2\.[0-9]+\.[0-9]+)", result.stdout.strip())
    if not version:
        raise ValueError("agentNodeVersion")
    return version[1]


def check_managed_policy(system=Path("/etc/opencode")):
    # OpenCode's system-managed settings outrank the runtime's tool permissions.
    candidates = ("opencode.json", "opencode.jsonc", "plugin", "plugins", "agent", "agents")
    if any((system / part).exists() or (system / part).is_symlink() for part in candidates):
        raise ValueError("agentNodeManagedPolicy")


def ready_models(main_url, key):
    request = Request(main_url + "/models", headers={"Authorization": "Bearer " + key})
    result = response_json(request, failure="agentNodeMain")
    models = result.get("data")
    if not isinstance(models, list):
        raise ValueError("agentNodeMain")
    return sorted({row["id"] for row in models if isinstance(row, dict) and isinstance(row.get("id"), str)
                   and MODEL_ID.fullmatch(row["id"])})


def team_request(endpoint, token, method, params, *, timeout=20):
    request = Request(endpoint, data=json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                      headers={"Authorization": "Bearer " + token, "Content-Type": "application/json",
                               "Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"})
    envelope = response_json(request, failure="agentNodeTeam", timeout=timeout, queue=True)
    value = envelope.get("result")
    if envelope.get("id") != 1 or not isinstance(value, dict) or value.get("isError") is True:
        raise ValueError("agentNodeTeam")
    return value


def team_call(endpoint, token, tool, arguments, **options):
    result = team_request(endpoint, token, "tools/call", {"name": tool, "arguments": arguments}, **options)
    data = result.get("structuredContent")
    if data is None:
        try:
            data = json.loads(result["content"][0]["text"])
        except (ValueError, TypeError, KeyError, IndexError):
            raise ValueError("agentNodeTeam") from None
    if not isinstance(data, dict):
        raise ValueError("agentNodeTeam")
    return data


def tool_names(endpoint, token, **options):
    result = team_request(endpoint, token, "tools/list", {}, **options)
    tools = result.get("tools")
    if not isinstance(tools, list):
        raise ValueError("agentNodeTeam")
    return {row["name"] for row in tools if isinstance(row, dict) and isinstance(row.get("name"), str)}


def normalize_team(settings, role):
    team_value = settings.get("team_url")
    if isinstance(team_value, str):
        team_value = re.sub(rf"/mcp(?:/(?:viewer|{WORKER_PATTERN}))?/?$", "", team_value).removesuffix("/")
    team_url = local_endpoint(team_value, "")
    worker_token, viewer_token = settings.get("worker_token"), settings.get("viewer_token")
    project = role_project(worker_token, role)
    if role_project(viewer_token, "viewer") != project:
        raise ValueError("agentNodeCredential")
    return {"project": project, "role": role, "team_url": team_url,
            "worker_token": worker_token, "viewer_token": viewer_token}


def normalize_settings(settings, role, *, for_probe=False, verify_executable=True):
    resolve_binary = trusted_binary if verify_executable else binary_location
    binary = resolve_binary(settings.get("binary"))
    main_url = local_endpoint(settings.get("main_url"), "/v1")
    main_key = settings.get("main_key")
    if not isinstance(main_key, str) or not re.fullmatch(r"[A-Za-z0-9_.~-]{16,256}", main_key):
        raise ValueError("agentNodeCredential")
    team = normalize_team(settings, role)
    model, context = settings.get("model"), settings.get("context", 8192)
    if not for_probe and (not isinstance(model, str) or not MODEL_ID.fullmatch(model)):
        raise ValueError("agentNodeModel")
    if type(context) is not int or not 2048 <= context <= 131072:
        raise ValueError("agentNodeContextInvalid")
    dispatch = settings.get("dispatch") or "prepared"
    if dispatch not in ("prepared", "tools"):
        raise ValueError("agentNodeDispatchMode")
    return {"schema": 1, **team, "binary": binary, "main_url": main_url, "main_key": main_key,
            "model": model or "", "context": context, "dispatch": dispatch, "share_attempts": settings.get("share_attempts") is True,
            "share_usage": settings.get("share_usage") is True}


def probe(settings):
    check_managed_policy()
    version = opencode_version(settings["binary"])
    models = ready_models(settings["main_url"], settings["main_key"])
    worker = tool_names(settings["team_url"] + "/mcp/" + settings["role"], settings["worker_token"])
    if not TEAM_WORKER_TOOLS <= worker:
        raise ValueError("agentNodeTeam")
    viewer = tool_names(settings["team_url"] + "/mcp/viewer", settings["viewer_token"])
    if "skills_read" not in viewer or TEAM_VIEWER_WRITES & viewer:
        raise ValueError("agentNodeTeam")
    sharing = "team_attempt_submit" in worker and "team_attempt_read" in viewer
    return {"version": version, "models": models, "project": settings["project"], "memory": "bm_read" in viewer,
            "share_attempts": sharing, "share_usage": sharing and "team_attempt_metrics_read" in viewer}


def load_profile(path, role):
    try:
        if (path.is_symlink() or not path.is_file() or path.stat().st_uid != os.getuid()
                or path.stat().st_mode & 0o077 or path.stat().st_size > 24 * 1024):
            raise ValueError
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("schema") != 1 or value.get("role") != role:
            raise ValueError
        profile = normalize_settings(value, role, verify_executable=False)
        if value.get("project") != profile["project"]:
            raise ValueError
        return profile
    except (ValueError, OSError, AttributeError):
        raise ValueError("agentNodeProfile") from None


class AgentNode:
    """Queue transport for TaskWorker. The model only receives a viewer token."""

    def __init__(self, root, role):
        if not is_worker_role(role):
            raise ValueError("scheduleRole")
        self.state = ServiceNode(root)
        self.root, self.role = self.state.root, role
        self.config = self.root / (role + ".agent.json")
        self.capacity_file = self.root / (role + ".capacity.json")
        runtime_id = sha256((str(ROOT) + "\n" + sys.executable).encode()).hexdigest()[:12]
        self.runner = self.root / (role + "-opencode-" + runtime_id)
        self.unit_id = "robot-agent-" + sha256(str(self.root).encode()).hexdigest()[:12]

    def locked(self, create=False):
        return self.state.locked(create)

    def load(self):
        return load_profile(self.config, self.role)

    def settings(self, fields, *, for_probe=False):
        saved = self.load() if self.config.exists() else {}
        handoff = {key: fields.get(key) for key in PROFILE_FIELDS}
        for key in ("main_key", "worker_token", "viewer_token"):
            if not handoff[key] and key in saved:
                handoff[key] = saved[key]
        return normalize_settings(handoff, self.role, for_probe=for_probe)

    def prepare(self, settings):
        source = shlex.quote(str(ROOT))
        python = shlex.quote(sys.executable)
        profile = shlex.quote(str(self.config))
        launcher = f"#!/bin/sh\ncd {source} || exit 1\nexec {python} -B -m service_node.opencode_runner {profile} {self.role}\n"
        if self.runner.is_symlink() or self.config.is_symlink():
            raise ValueError("agentNodeProfile")
        if self.config.exists() and self.load()["project"] != settings["project"]:
            raise ValueError("agentNodeProject")
        if self.runner.exists():
            if not self.runner.is_file() or not os.access(self.runner, os.X_OK) or self.runner.stat().st_size > 8192:
                raise ValueError("agentNodeProfile")
            if self.runner.read_text(encoding="utf-8") != launcher:
                raise ValueError("agentNodeProfile")
        else:
            descriptor = os.open(self.runner, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(launcher)
        save_config(self.config, settings)

    def restore_profile(self, previous):
        if previous is not None:
            save_config(self.config, previous)
            return
        descriptor, location = mkstemp(prefix=self.role + "-unconfirmed-", suffix=".json", dir=self.root)
        os.close(descriptor)
        os.replace(self.config, location)

    def task_operation(self, config, role, tool, arguments, **options):
        if role != self.role or tool not in ("items_read", "advance"):
            raise ValueError("agentNodeTeam")
        if tool == "advance" and any(operation.get("op") == "claim" for operation in arguments.get("ops", ())):
            trusted_binary(config["binary"])
        envelope = team_call(config["team_url"] + "/mcp/" + role, config["worker_token"], tool, arguments, **options)
        if envelope.get("ok") is not True or not isinstance(envelope.get("data"), dict):
            raise ValueError("agentNodeTeam")
        return envelope["data"]

    @staticmethod
    def capacity_identity(config):
        return sha256((config["main_url"] + "\n" + config["model"]).encode()).hexdigest()

    def check_capacity(self, config):
        trusted_binary(config["binary"])
        query = urlencode({"model": config["model"]})
        request = Request(config["main_url"] + "/model-capacity?" + query,
                          headers={"Authorization": "Bearer " + config["main_key"]})
        try:
            observed = response_json(request, failure="agentNodeMain", timeout=4, allow_missing=True)
            if observed is None:
                state = "legacy"
            elif observed.get("model") == config["model"] and observed.get("state") in ("ready", "busy", "unavailable"):
                state = observed["state"]
            else:
                state = "unknown"
        except ValueError as error:
            state = "access_denied" if str(error) == "agentNodeCredential" else "unknown"
        return self.record_capacity(config,state)

    def record_capacity(self, config, state):
        stamp = {"identity": self.capacity_identity(config), "state": state,
                 "observed_at": datetime.now(timezone.utc).isoformat(), "model": config["model"]}
        save_config(self.capacity_file, stamp)
        return state

    def permit_request(self, config, path, body, *, allow_missing=False):
        target = Request(config["main_url"] + path, data=json.dumps(body).encode(),
                         headers={"Authorization":"Bearer " + config["main_key"], "Content-Type":"application/json"})
        return response_json(target,failure="agentNodeMain",timeout=4,allow_missing=allow_missing)

    @contextmanager
    def model_admission(self, config, timeout):
        trusted_binary(config["binary"])
        permit = None
        legacy = False
        try:
            observed = self.permit_request(config, "/agent-permit",
                                           {"model":config["model"], "ttl_seconds":timeout + 90}, allow_missing=True)
            if observed is None:
                legacy = True
                state = self.check_capacity(config)
            elif observed.get("model") != config["model"]:
                state = "unknown"
            else:
                state = observed.get("state")
                value = observed.get("permit")
                if state == "ready" and isinstance(value,str) and re.fullmatch(r"[0-9a-f]{32}",value):
                    permit = value
                elif state not in ("busy", "unavailable"):
                    state = "unknown"
        except ValueError as error:
            state = "access_denied" if str(error) == "agentNodeCredential" else "unknown"
        try:
            if not legacy:
                self.record_capacity(config,state)
            yield state
        except AdapterCleanupError:
            # A runner may still be using the model. Its permit expires independently.
            permit = None
            raise
        finally:
            if permit is not None:
                try:
                    self.permit_request(config,"/agent-permit-release",{"permit":permit})
                except ValueError:
                    pass

    def last_capacity(self, config):
        if config is None or not self.capacity_file.is_file() or self.capacity_file.is_symlink():
            return None
        try:
            info = self.capacity_file.stat()
            if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 4096:
                return None
            value = json.loads(self.capacity_file.read_text())
            stamp = datetime.fromisoformat(value["observed_at"])
            if (stamp.tzinfo is None or value["state"] not in CAPACITY_STATES or value["model"] != config["model"]
                    or value["identity"] != self.capacity_identity(config)):
                return None
            return {key: value[key] for key in ("state", "observed_at", "model")}
        except (OSError, TypeError, KeyError, ValueError):
            return None

    def recent_attempts(self):
        return self.state.recent_attempts(role=self.role)

    def share_attempt(self, config, claim, receipt, path):
        if not config["share_attempts"]:
            return None
        attempt_id = receipt["attempt_id"]
        if receipt["status"] not in OUTCOMES or claim.get("claimRef") != attempt_id:
            return {"state": "unconfirmed"}
        task_id = receipt["task_id"]
        claimed_at = timestamp(claim.get("originalClaimedAt"))
        digest = sha256(path.read_bytes()).hexdigest()
        identity = receipt_key(task_id, self.role, claimed_at)
        data = {"task_id": task_id, "attempt_id": attempt_id, "claimed_at": claimed_at, "model": config["model"],
                "outcome": receipt["status"], "elapsed_ms": round(receipt["elapsed_s"] * 1000),
                "receipt_sha256": digest}
        usage = (receipt["result"] or {}).get("usage")
        if config["share_usage"] and usage is not None:
            data["usage"] = usage
        endpoint = config["team_url"] + "/mcp/" + self.role
        for _ in range(2):
            try:
                confirmed = team_call(endpoint, config["worker_token"], "team_attempt_submit", data, timeout=8)
                if (all(confirmed.get(key) == data[key] for key in ("task_id", "attempt_id", "receipt_sha256"))
                        and confirmed.get("receipt_id") == identity
                        and ("usage" not in data or confirmed.get("usage_recorded") is True)):
                    return {"state": "stored", "receipt_id": identity}
            except ValueError:
                continue
        return {"state": "unconfirmed", "receipt_id": identity}

    def view(self):
        if not self.config.is_file():
            return None
        config = self.load()
        return {key: config[key] for key in ("binary", "model", "main_url", "team_url", "project", "context", "dispatch", "share_attempts")}

    def worker(self, timeout=600, *, runner=None):
        return TaskWorker(self, self.role, self.runner if runner is None else runner,
                          run_timeout=timeout, admission=self.model_admission, share_attempt=self.share_attempt,
                          read_usage=runner is None or Path(runner).resolve() == self.runner)


def agent_action(root, data):
    from .schedule import WorkerSchedule

    role, action = data.get("role"), data.get("action")
    node = AgentNode(root, role)
    if action == "team-check":
        from .team_connection import check_team_connection

        saved = node.load() if node.config.exists() else {}
        fields = {key: data.get(key) or saved.get(key) for key in TEAM_FIELDS}
        return check_team_connection(normalize_team(fields, role), data.get("task_id"))
    schedule = WorkerSchedule(node, agent_node=True)
    if action == "status":
        profile = node.view()
        return {"profile": profile, "schedule": schedule.status(role), "attempts": node.recent_attempts(),
                "capacity": node.last_capacity(profile)}
    if action == "pause":
        return {"schedule": schedule.pause(role)}
    if action == "resume":
        trusted_binary(node.load()["binary"])
        return {"schedule": schedule.activate(role)}
    if action not in ("probe", "configure"):
        raise ValueError("agentNodeAction")
    settings = node.settings(data, for_probe=action == "probe")
    checked = probe(settings)
    if action == "probe":
        return checked
    if settings["model"] not in checked["models"]:
        raise ValueError("agentNodeModel")
    settings["share_attempts"] = checked.get("share_attempts") is True
    settings["share_usage"] = checked.get("share_usage") is True
    interval, timeout = data.get("interval", 300), data.get("timeout", 600)
    if type(interval) is not int or not 15 <= interval <= 86400 or type(timeout) is not int or not 1 <= timeout <= 3600:
        raise ValueError("scheduleInterval")
    # Establish the private workspace before serializing this role's queue poll and update.
    with node.locked(create=True):
        pass
    with worker_lock(node.root, role) as available:
        if not available:
            raise ValueError("agentNodeBusy")
        with node.locked():
            previous = node.load() if node.config.exists() else None
            node.prepare(settings)
        try:
            active = schedule.update(role, str(node.runner), interval, timeout)
        except (OSError, ValueError, subprocess.SubprocessError):
            with node.locked():
                node.restore_profile(previous)
            raise
    return {**checked, "profile": node.view(), "schedule": active}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--role", required=True)
    parser.add_argument("action", choices=("probe", "configure", "status", "pause", "resume", "run-once", "team-check"))
    args = parser.parse_args()
    try:
        data = json.load(sys.stdin) if args.action in ("probe", "configure", "team-check") else {}
        if not isinstance(data, dict):
            raise ValueError("agentNodeProfile")
        if args.action == "run-once":
            receipt = AgentNode(args.state, args.role).worker().tick()
        else:
            receipt = agent_action(args.state, {**data, "role": args.role, "action": args.action})
        print(json.dumps(receipt, ensure_ascii=False))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Agent Node: {error}\n")


if __name__ == "__main__":
    main()
