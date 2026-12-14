"""Manage only the Compose project and credentials owned by this Service Node."""

from contextlib import contextmanager
from dataclasses import dataclass, replace
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler
from uuid import uuid4

from model_server.cluster_enrollment import private_file, save_config
from model_server.team_roles import DEFAULT_WORKERS, gateway_worker, is_worker_role


from .network import DOCKER, address_pool_exhausted, docker_network_settings, private_pool, verify_unused_pool


COMPOSE = Path(__file__).with_name("compose.yaml")
NETWORK_COMPOSE = Path(__file__).with_name("compose-network.yaml")
MEMORY_PROBE = Path(__file__).with_name("memory_probe.py")
EMBEDDING_SEED = Path(__file__).with_name("embedding_seed.py")
TEAM_MEMORY_BOOTSTRAP = Path(__file__).with_name("team_memory_bootstrap.py")
DEFAULT_TASK_PORT = 31301
# A saved JSON receipt escapes Unicode and may be larger than the adapter's stdout.
MAX_ATTEMPT_RECEIPT_BYTES = 160 * 1024
ROLES = {
    "operator": ("human", ["admin"]),
    "worker-one": ("agent", ["read", "advance"]),
    "worker-two": ("agent", ["read", "advance"]),
    "viewer": ("agent", ["read"]),
}
TRANSIENT_QUEUE_HTTP = frozenset((429, 500, 502, 503, 504))
MAX_AUTHORIZATION_BYTES = 16384
CLOUD_REVIEW_ROLE = "cloud-reviewer"
CLOUD_PROPOSAL_ROLE = "cloud-review-proposals"
TASK_ID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")


class ComposeTimedOut(ValueError):
    """Docker Compose exceeded the deadline for the requested operation."""


class QueueUnavailable(ValueError):
    """The queue transport did not confirm an operation."""


def cloud_review_tag(project):
    return project + "-cloud-review"


def worker_permissions(workers, *, sharing, cloud_review=False, cloud_proposals=False):
    permissions = {**ROLES, **{role: ("agent", ["read", "advance"]) for role in workers}}
    if sharing:
        permissions.update({gateway_worker(role): ("agent", ["read", "advance", "write-notes"]) for role in workers})
    if cloud_review:
        permissions[CLOUD_REVIEW_ROLE] = ("agent", ["read"])
    if cloud_proposals:
        permissions[CLOUD_PROPOSAL_ROLE] = ("agent", ["read", "write-notes"])
    return permissions


def authorization_entry(project, role, kind, capabilities, digest):
    record = {"id": role, "kind": kind, "capabilities": capabilities, "token_sha256": digest}
    if kind == "agent":
        allowed_tag = cloud_review_tag(project) if role in (CLOUD_REVIEW_ROLE, CLOUD_PROPOSAL_ROLE) else project
        record["scope"] = {"tags_include": [allowed_tag]}
    return record


@dataclass(frozen=True)
class QueueGrants:
    workers: tuple[str, ...] = DEFAULT_WORKERS
    sharing: bool = False
    cloud_review: bool = False
    cloud_proposals: bool = False

    def permissions(self):
        return worker_permissions(self.workers, sharing=self.sharing,
                                  cloud_review=self.cloud_review, cloud_proposals=self.cloud_proposals)


class ServiceNode:
    def __init__(self, root):
        self.root = Path(root).expanduser().absolute()
        self.config = self.root / "service.json"

    @contextmanager
    def locked(self, create=False):
        if create:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if (self.root.is_symlink() or not self.root.is_dir()
                or self.root.stat().st_mode & 0o077):
            raise ValueError("Use an owner-only Service Node directory.")
        fd = os.open(self.root / "service.lock", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ValueError("Another operation for this Service Node is still running.") from error
            yield

    def load(self):
        if not self.config.is_file() or self.config.is_symlink() or self.config.stat().st_mode & 0o077:
            raise ValueError("Initialize this Service Node first.")
        value = json.loads(self.config.read_text())
        if (not isinstance(value, dict) or value.get("schema") != 1
                or not re.fullmatch(r"robot-service-[a-f0-9]{12}", str(value.get("project")))
                or not valid_port(value.get("task_port"))):
            raise ValueError("The saved Service Node configuration is invalid.")
        if "network_pool" in value:
            private_pool(value["network_pool"])
        return value

    def read_key(self, role):
        path = self.root / (role + ".key")
        if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
            raise ValueError(f"The {role} key must be an owner-only regular file.")
        value = path.read_text(encoding="ascii").strip()
        if not re.fullmatch(r"[a-zA-Z0-9_-]{43}", value):
            raise ValueError(f"The {role} key is invalid.")
        return value

    def authorization(self, config, roles, *, create=False):
        entries = []
        for role, (kind, capabilities) in roles.items():
            path = self.root / (role + ".key")
            if create and not path.exists() and not path.is_symlink():
                private_file(path, secrets.token_urlsafe(32) + "\n")
            digest = sha256(self.read_key(role).encode("ascii")).hexdigest()
            entries.append(authorization_entry(config["project"], role, kind, capabilities, digest))
        return {"version": 1, "tokens": entries}

    def read_authorization(self):
        path = self.root / "api-tokens.json"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_AUTHORIZATION_BYTES:
            raise ValueError("The task authorization file is invalid.")
        return json.loads(path.read_text())

    def queue_grants(self, config, *, check_all_keys=True):
        manifest = self.read_authorization()
        rows = manifest.get("tokens") if isinstance(manifest, dict) else None
        if (not isinstance(rows, list) or set(manifest) != {"version", "tokens"} or type(manifest["version"]) is not int
                or manifest["version"] != 1 or any(not isinstance(row, dict) or not isinstance(row.get("id"), str)
                or not isinstance(row.get("token_sha256"), str) for row in rows)):
            raise ValueError("The task authorization file is invalid.")
        if len({row["token_sha256"] for row in rows}) != len(rows):
            raise ValueError("Give each role its own queue credential.")
        extras = (row["id"] for row in rows if is_worker_role(row["id"]) and row["id"] not in DEFAULT_WORKERS)
        workers = (*DEFAULT_WORKERS, *dict.fromkeys(extras))
        sharing = any(row["id"].startswith("gateway-") for row in rows)
        cloud_review = any(row["id"] == CLOUD_REVIEW_ROLE for row in rows)
        cloud_proposals = any(row["id"] == CLOUD_PROPOSAL_ROLE for row in rows)
        grants = QueueGrants(workers, sharing, cloud_review, cloud_proposals)
        permissions = grants.permissions()
        if len(rows) != len(permissions) or cloud_proposals and not cloud_review:
            raise ValueError("The task authorization file differs from this workspace's roles.")
        for row, (role, (kind, caps)) in zip(rows, permissions.items(), strict=True):
            digest = row["token_sha256"]
            if not re.fullmatch(r"[a-f0-9]{64}", digest) or row != authorization_entry(config["project"], role, kind, caps, digest):
                raise ValueError("The task authorization file differs from this workspace's roles.")
            path = self.root / (role + ".key")
            if check_all_keys or path.exists() or path.is_symlink():
                if sha256(self.read_key(role).encode("ascii")).hexdigest() != digest:
                    raise ValueError("The task authorization file differs from this workspace's credentials.")
        return grants

    def authorization_roles(self, config, *, check_all_keys=True):
        grants = self.queue_grants(config, check_all_keys=check_all_keys)
        return grants.workers, grants.sharing, grants.cloud_review

    def worker_roster(self, config, *, check_all_keys=True):
        workers, sharing, _ = self.authorization_roles(config, check_all_keys=check_all_keys)
        return workers, sharing

    def attempt_sharing(self, config):
        return self.worker_roster(config, check_all_keys=False)[1]

    def initialize(self, port, *, share_attempts=False, network_pool=None):
        if not valid_port(port):
            raise ValueError("The local task port must be between 1024 and 65535.")
        pool = private_pool(network_pool) if network_pool is not None else None
        with self.locked(create=True):
            if self.config.exists() or self.config.is_symlink():
                config = self.load()
                if port != config["task_port"]:
                    raise ValueError("This workspace already uses a different task port.")
                if pool is not None and config.get("network_pool") != str(pool):
                    raise ValueError("serviceNodeNetworkFixed")
            else:
                config = {"schema": 1, "project": "robot-service-" + secrets.token_hex(6), "task_port": port}
                if pool is not None:
                    verify_unused_pool(pool)
                    config["network_pool"] = str(pool)
                save_config(self.config, config)
            tokens = self.root / "api-tokens.json"
            if tokens.exists() or tokens.is_symlink():
                grants = self.queue_grants(config)
                if share_attempts and not grants.sharing:
                    raise ValueError("Enable attempt sharing for the existing Service Node while its queue is stopped.")
            else:
                grants = QueueGrants(sharing=share_attempts)
                manifest = self.authorization(config, grants.permissions(), create=True)
                save_config(tokens, manifest)
            # The non-root container reads the hashes through a read-only bind mount.
            tokens.chmod(0o644)
            return {**config, "roles": list(replace(grants, sharing=False).permissions()),
                    "workers": list(grants.workers), "cloud_review": grants.cloud_review, "cloud_proposals": grants.cloud_proposals}

    def save_worker_roster(self, config, grants, *, stop_code="teamWorkersStopQueue"):
        if self.compose(config, ["ps", "--status", "running", "--quiet", "tasks"], limit=12).strip():
            raise ValueError(stop_code)
        expected = self.authorization(config, grants.permissions(), create=True)
        if len(json.dumps(expected, indent=2).encode("ascii")) + 1 > MAX_AUTHORIZATION_BYTES:
            raise ValueError("teamWorkersLimit")
        path = self.root / "api-tokens.json"
        save_config(path, expected)
        path.chmod(0o644)

    def register_worker(self, role):
        if not is_worker_role(role):
            raise ValueError("scheduleRole")
        with self.locked():
            config = self.load()
            grants = self.queue_grants(config)
            if role not in grants.workers:
                self.save_worker_roster(config, replace(grants, workers=(*grants.workers, role)))
            return {"worker": role, "workers": list(self.worker_roster(config)[0])}

    def enable_attempt_sharing(self):
        with self.locked():
            config = self.load()
            manifest = self.root / "api-tokens.json"
            grants = self.queue_grants(config)
            if not grants.sharing:
                self.save_worker_roster(config, replace(grants, sharing=True), stop_code="teamAttemptsStopQueue")
            manifest.chmod(0o644)
            return {"project": config["project"], "attempt_sharing": self.attempt_sharing(config)}

    def enable_cloud_review(self):
        with self.locked():
            config = self.load()
            grants = self.queue_grants(config)
            if not grants.cloud_review:
                self.save_worker_roster(config, replace(grants, cloud_review=True), stop_code="cloudReviewStopQueue")
                if not self.authorization_roles(config)[2]:
                    raise ValueError("cloudReviewUnavailable")
            return {"cloud_review": True, "role": CLOUD_REVIEW_ROLE}

    def enable_cloud_proposals(self):
        with self.locked():
            config = self.load()
            grants = self.queue_grants(config)
            if not grants.cloud_review:
                raise ValueError("cloudProposalEnableReview")
            if not grants.cloud_proposals:
                self.save_worker_roster(config, replace(grants, cloud_proposals=True), stop_code="cloudProposalStopQueue")
            if not self.queue_grants(config).cloud_proposals:
                raise ValueError("cloudProposalUnavailable")
            return {"cloud_proposals": True}

    def compose(self, config, args, *, limit, stdin=None):
        env = {name: value for name, value in os.environ.items() if not name.startswith("COMPOSE_")}
        env["ROBOT_SERVICE_TASK_PORT"] = str(config["task_port"])
        env["ROBOT_SERVICE_EMBEDDING_SEED"] = str(EMBEDDING_SEED)
        env["ROBOT_SERVICE_TEAM_MEMORY_BOOTSTRAP"] = str(TEAM_MEMORY_BOOTSTRAP)
        env["ROBOT_SERVICE_TEAM_MEMORY_PORT"] = str(config.get("team_memory_port", 0))
        command = [*DOCKER, "compose", "--ansi", "never", "--project-directory", str(self.root),
                   "--project-name", config["project"], "-f", str(COMPOSE)]
        if "network_pool" in config:
            env.update(docker_network_settings(private_pool(config["network_pool"])))
            command.extend(["-f", str(NETWORK_COMPOSE)])
        try:
            return subprocess.run([*command, *args], env=env, text=True, timeout=limit, input=stdin, check=True,
                                  capture_output=True).stdout
        except subprocess.TimeoutExpired as error:
            raise ComposeTimedOut("Docker Compose is taking longer than expected. Check the services and try again.") from error
        except subprocess.CalledProcessError as error:
            output = (error.stderr or error.stdout or "").strip()
            if address_pool_exhausted(output):
                raise ValueError("serviceNodeAddressPoolEmpty") from None
            detail = output.splitlines()
            raise ValueError(detail[-1][:240] if detail else "Docker Compose could not run this operation.") from error

    def start(self):
        with self.locked():
            config = self.load()
            self.compose(config, ["up", "--detach", "--wait", "--wait-timeout", "180", "--pull", "missing"], limit=360)
            return self.check_services(config, memory_timeout=45)

    def check(self):
        with self.locked():
            return self.check_services(self.load())

    def check_services(self, config, *, memory_timeout=15):
        queue = self.task_operation(config, "viewer", "items_read", {"select": "list", "limit": 1})
        if not isinstance(queue.get("items"), list):
            raise ValueError("The task service did not return a queue.")
        try:
            response = self.compose(config, ["exec", "-T", "memory", "python", "-"],
                                    limit=memory_timeout, stdin=MEMORY_PROBE.read_text())
        except ComposeTimedOut:
            raise ValueError("serviceNodeMemoryCheckPending") from None
        memory = json.loads(response)
        if memory.get("project") != "main" or memory.get("read") is not True:
            raise ValueError("Basic Memory did not read the shared project.")
        grants = self.queue_grants(config)
        return {**config, "tasks": True, "memory": True, "attempt_sharing": grants.sharing, "workers": list(grants.workers),
                "cloud_review": grants.cloud_review, "cloud_proposals": grants.cloud_proposals,
                "task_mcp": f"http://127.0.0.1:{config['task_port']}/mcp",
                "memory_project": memory["project"]}

    def task_operation(self, config, role, tool, arguments, *, timeout=5):
        endpoint = f"http://127.0.0.1:{config['task_port']}/api/v1/ops/{tool}"
        headers = {"Authorization": "Bearer " + self.read_key(role), "Content-Type": "application/json"}
        request = Request(endpoint, data=json.dumps(arguments).encode(), headers=headers)
        try:
            with build_opener(ProxyHandler({})).open(request, timeout=timeout) as response:
                raw = response.read(2 * 1024 * 1024 + 1)
                if len(raw) > 2 * 1024 * 1024:
                    raise ValueError("The task service returned too much data.")
                result = json.loads(raw)
        except HTTPError as error:
            if error.code in TRANSIENT_QUEUE_HTTP:
                raise QueueUnavailable("The task service did not answer in time.") from error
            raise ValueError("The task service rejected the operation.") from error
        except (URLError, TimeoutError, ConnectionError) as error:
            raise QueueUnavailable("The task service did not answer in time.") from error
        if not isinstance(result, dict) or result.get("ok") is not True or not isinstance(result.get("data"), dict):
            raise ValueError("The task service did not verify the operation.")
        return result["data"]

    def create_task(self, title, description, request_id, *, cloud_review=False):
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 160:
            raise ValueError("A task title must be between 1 and 160 characters.")
        if not isinstance(description, str) or not 1 <= len(description.strip()) <= 3000:
            raise ValueError("Describe how to verify the task, up to 3,000 characters.")
        if not isinstance(request_id, str) or not re.fullmatch(r"[a-f0-9-]{36}", request_id):
            raise ValueError("A task submission must have a valid request ID.")
        if type(cloud_review) is not bool:
            raise ValueError("cloudReviewInput")
        with self.locked():
            config = self.load()
            tag = config["project"]
            enabled = self.authorization_roles(config)[2]
            if cloud_review and not enabled:
                raise ValueError("cloudReviewUnavailable")
            tags = [tag, cloud_review_tag(tag)] if cloud_review else [tag]
            root = self.create_item(config, {"type": "project", "title": "Robot-System team tasks",
                                           "tags": [tag], "idempotencyKey": tag + "-root-v1"})
            task = self.create_item(config, {"type": "task", "title": title.strip(), "description": description.strip(),
                                           "tags": tags, "parentId": root["id"], "idempotencyKey": request_id})
            if enabled:
                observed = self.visibility_item(config, task["id"])
                if (cloud_review_tag(tag) in observed["tags"]) != cloud_review:
                    raise ValueError("cloudReviewConflict")
            return {"id": task["id"], "parent_id": root["id"], "project": tag, "cloud_review": cloud_review}

    def visibility_item(self, config, task_id):
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            raise ValueError("cloudReviewInput")
        item = self.task_operation(config, "operator", "items_read", {"select": "get", "itemId": task_id})
        tags = item.get("tags")
        if (item.get("id") != task_id or item.get("type") != "task" or not isinstance(tags, list)
                or config["project"] not in tags or not all(isinstance(tag, str) for tag in tags)
                or type(item.get("version")) is not int):
            raise ValueError("cloudReviewInput")
        return item

    def cloud_visibility(self, task_id, *, withdraw=False, prepare_submission=False):
        with self.locked():
            config = self.load()
            item = self.visibility_item(config, task_id)
            marker = cloud_review_tag(config["project"])
            if withdraw and marker in item["tags"]:
                change = {"op": "update", "id": task_id, "expectedVersion": item["version"],
                          "tags": [tag for tag in item["tags"] if tag != marker]}
                page = self.task_operation(config, "operator", "items_write", {"atomic": True, "ops": [change]})
                results = page.get("results")
                if (not isinstance(results, list) or len(results) != 1 or not isinstance(results[0], dict)
                        or results[0].get("ok") is not True or results[0].get("id") != task_id):
                    raise ValueError("cloudReviewConflict")
                item = self.visibility_item(config, task_id)
                if marker in item["tags"]:
                    raise ValueError("cloudReviewConflict")
            shared = marker in item["tags"]
            result = {"id": task_id, "cloud_review": shared}
            if shared:
                result["token_claims"] = {"project": config["project"], "sub": CLOUD_REVIEW_ROLE,
                                          "role": CLOUD_REVIEW_ROLE, "task_id": task_id}
            if prepare_submission:
                if not shared or not self.queue_grants(config).cloud_proposals:
                    raise ValueError("cloudSubmissionUnavailable")
                result["token_claims"]["submission_id"] = str(uuid4())
            return result

    def create_item(self, config, fields):
        result = self.task_operation(config, "operator", "items_write", {"atomic": True, "ops": [{"op": "create", **fields}]})
        items = result.get("results", [])
        if len(items) != 1 or not items[0].get("ok") or not items[0].get("id"):
            raise ValueError("The task service did not confirm the task ID.")
        return items[0]

    def connection(self, role):
        if role != "viewer" and not is_worker_role(role):
            raise ValueError("serviceNodeRole")
        with self.locked():
            config = self.load()
            if role != "viewer" and role not in self.worker_roster(config)[0]:
                raise ValueError("serviceNodeRole")
            return {"url": f"http://127.0.0.1:{config['task_port']}/mcp",
                    "project": config["project"], "token": self.read_key(role)}

    def recent_attempts(self, limit=6, *, role=None):
        attempts = self.root / "attempts"
        if self.root.is_symlink() or attempts.is_symlink() or not attempts.is_dir():
            return []
        attempts = attempts.resolve()
        candidates = []
        for path in attempts.glob("*/*/receipt.json"):
            try:
                if (re.fullmatch(r"[a-f0-9-]{36}", path.parent.parent.name)
                        and re.fullmatch(r"[a-f0-9]{24}", path.parent.name)
                        and path.resolve() == path and path.is_file()):
                    candidates.append((path.stat().st_mtime, path))
            except (OSError, RuntimeError):
                continue
        results = []
        for _, path in sorted(candidates, reverse=True):
            if len(results) >= limit:
                break
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                with os.fdopen(fd, "rb") as file:
                    if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
                        continue
                    raw = file.read(MAX_ATTEMPT_RECEIPT_BYTES + 1)
                if len(raw) > MAX_ATTEMPT_RECEIPT_BYTES:
                    continue
                value = json.loads(raw)
                if (value["task_id"] != path.parent.parent.name or value["attempt_id"] != path.parent.name
                        or not is_worker_role(value["role"])
                        or (role is not None and value["role"] != role)
                        or value["status"] not in ("awaiting_review", "lease_lost", "lease_unconfirmed",
                                                   "runner_failed", "runner_timeout", "invalid_result")):
                    continue
                entry = {key: value[key] for key in ("task_id", "attempt_id", "role", "status", "elapsed_s", "recorded_at", "result")}
                publication = attempt_publication(path.parent / "publication.json")
                if publication:
                    entry["publication"] = publication
                results.append(entry)
            except (OSError, ValueError, TypeError, KeyError):
                continue
        return results

    def stop(self):
        with self.locked():
            config = self.load()
            self.compose(config, ["--profile", "team-memory", "stop", "--timeout", "15"], limit=55)
            return {"project": config["project"], "stopped": True}


def valid_port(value):
    return type(value) is int and 1024 <= value <= 65535


def attempt_publication(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid != os.getuid():
                return None
            raw = file.read(1025)
        if len(raw) > 1024:
            return None
        result = json.loads(raw)
        if not isinstance(result, dict) or result.get("state") not in ("stored", "unconfirmed"):
            return None
        receipt_id = result.get("receipt_id")
        if isinstance(receipt_id, str) and re.fullmatch(r"agent-attempt-[a-f0-9]{32}", receipt_id):
            return {"state": result["state"], "receipt_id": receipt_id}
        return {"state": "unconfirmed"}
    except (OSError, ValueError):
        return None
