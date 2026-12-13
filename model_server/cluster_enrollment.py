"""Main panel enrollment with confirmed SSH fingerprints and persistent worker records."""

from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from threading import Lock
from time import time

from .cluster_fingerprint import node_endpoint, scan_host_key
from .cluster_plan import digest
from .cluster_ssh import SSHWorker
from .cluster_store import sync_directory
from .common import Conflict, model_id

NODE_LOCATIONS = {"unspecified", "local", "cloud"}


def node_location(value):
    if not isinstance(value, str) or value not in NODE_LOCATIONS:
        raise ValueError("Choose local, cloud, or unspecified for the Node location.")
    return value


@dataclass(frozen=True)
class Enrollment:
    node: str
    host: str
    ssh_port: int
    user: str
    identity: str
    fingerprint: str
    model: str
    revision: str
    worker_port: int
    worker_key: str = field(repr=False)
    mode: str
    bot_role: str | None
    location: str

    @classmethod
    def parse(cls, value):
        port = value.get("ssh_port", 22)
        host = node_endpoint(value.get("host"), port)
        worker_port = value.get("worker_port", 8788)
        if type(worker_port) is not int or not 1 <= worker_port <= 65535:
            raise ValueError("Choose a valid Model Server port.")
        fingerprint = value.get("fingerprint")
        if not isinstance(fingerprint, str) or not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", fingerprint):
            raise ValueError("Paste the trusted Ed25519 SHA-256 fingerprint from the Node console.")
        key = value.get("worker_key")
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{24,96}", key):
            raise ValueError("Enter the Node model's inference credential.")
        user = value.get("ssh_user", "ubuntu")
        if not isinstance(user, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.-]{0,63}", user):
            raise ValueError("Enter a valid Node SSH user.")
        mode = value.get("mode", "model")
        role = value.get("bot_role")
        if mode not in ("model", "bot") or role not in (None, "cluster-engineer", "release-verifier"):
            raise ValueError("Choose a supported Node mode and role.")
        if mode == "bot" and role is None:
            raise ValueError("Choose the ZeroClaw role for this Bot Node.")
        return cls(model_id(value.get("node")), str(host), port, user, model_id(value.get("identity")),
                   fingerprint, model_id(value.get("model")), digest(value.get("revision")),
                   worker_port, key, mode, role, node_location(value.get("location", "unspecified")))


def private_file(path, value):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="ascii") as output:
        output.write(value)
        output.flush()
        os.fsync(output.fileno())


def save_config(path, document):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, prefix=".main-panel-", delete=False,
                                     encoding="utf-8") as output:
        json.dump(document, output, indent=2)
        output.write("\n")
        output.flush()
        os.fsync(output.fileno())
    os.replace(output.name, path)
    sync_directory(path.parent)


class NodePanel:
    def __init__(self, config, settings, options, operator, credentials, status_key, status, prepare, commit_worker,
                 send_to_bot, set_maintenance, set_location):
        self.config = config
        self.settings = settings
        self.operator = ("Bearer " + operator).encode("ascii")
        self.credentials = credentials
        self.status_key = status_key
        self.status = status
        self.prepare = prepare
        self.commit_worker = commit_worker
        self.send_to_bot = send_to_bot
        self.set_maintenance = set_maintenance
        self.set_location = set_location
        self.lock = Lock()
        self.handoff_folder = (config.parent / options["handoff_dir"]).resolve(strict=True) if options.get("handoff_dir") else None
        if self.handoff_folder is not None and (not self.handoff_folder.is_dir()
                or self.handoff_folder.stat().st_mode & 0o077):
            raise ValueError("The Studio handoff directory must be private.")
        self.identities = {model_id(alias): (config.parent / path).resolve(strict=True)
                           for alias, path in options["identities"].items()}
        if not self.identities or not all(path.is_file() for path in self.identities.values()):
            raise ValueError("Configure at least one named SSH identity file for the Main panel.")
        self.provisioners = {model_id(alias): (config.parent / path).resolve(strict=True)
                             for alias, path in options.get("provisioning_identities", {}).items()}
        if any(alias not in self.identities or not path.is_file() or path == self.identities[alias]
               for alias, path in self.provisioners.items()):
            raise ValueError("Use a separate provisioning key for each Bot Node identity.")

    def describe(self):
        rows = {entry["node"]: entry for entry in self.settings["replicas"]}
        nodes = self.status()["nodes"]
        return {"identities": sorted(self.identities),
                "identity_public_keys": self.identity_public_keys(),
                "bot_profiles": sorted(self.provisioners),
                "nodes": [{**node, "mode": rows.get(node["id"], {}).get("node_mode", "model"),
                           "assistant": rows.get(node["id"], {}).get("assistant")} for node in nodes]}

    def identity_public_keys(self):
        keys = {}
        for alias, identity in self.identities.items():
            path = identity.with_name(identity.name + ".pub")
            if path.is_file() and not path.is_symlink() and path.stat().st_size <= 1024:
                key = re.match(r"^ssh-ed25519 [A-Za-z0-9+/=]+", path.read_text(encoding="ascii", errors="ignore"))
                if key:
                    keys[alias] = key[0]
        return keys

    def accept_handoff(self, ticket):
        if self.handoff_folder is None or not isinstance(ticket, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}", ticket):
            raise ValueError("main_handoff_invalid")
        ident = sha256(ticket.encode("ascii")).hexdigest()
        path = self.handoff_folder / f"{ident}.json"
        with self.lock:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 128:
                raise ValueError("main_handoff_invalid")
            record = json.loads(path.read_text(encoding="ascii"))
            expires = record.get("expires")
            if type(expires) is not int or time() >= expires:
                raise ValueError("main_handoff_invalid")
            private_file(path.with_suffix(".used"), "")
        return self.operator.decode("ascii").removeprefix("Bearer ")

    def scan(self, value):
        key = scan_host_key(value.get("host"), value.get("ssh_port", 22))
        return {"fingerprint": key.fingerprint, "host": key.address, "port": key.port}

    def chat(self, value):
        node = model_id(value.get("node"))
        message = value.get("message")
        if not isinstance(message, str) or not 1 <= len(message.strip()) <= 2000:
            raise ValueError("Enter a message of up to 2,000 characters.")
        record = next((row for row in self.settings["replicas"] if row["node"] == node and row.get("assistant")), None)
        if record is None:
            raise ValueError("Choose a configured Bot Node.")
        key = (self.config.parent / record["assistant_key_file"]).read_text(encoding="ascii").strip()
        return self.send_to_bot(record, key, message.strip())

    def maintenance(self, value):
        node = model_id(value.get("node"))
        enabled = value.get("enabled")
        allow_outage = value.get("allow_outage", False)
        if type(enabled) is not bool or type(allow_outage) is not bool:
            raise ValueError("Supply a maintenance choice and a model availability choice as booleans.")
        with self.lock:
            return self.set_maintenance(node, enabled, allow_outage, lambda: self.save_node(node, maintenance=enabled))

    def update_location(self, value):
        node = model_id(value.get("node"))
        location = node_location(value.get("location"))
        with self.lock:
            return self.set_location(node, location, lambda: self.save_node(node, location=location))

    def save_node(self, node, **fields):
        rows = [{**row, **fields} if row["node"] == node else row for row in self.settings["replicas"]]
        settings = {**self.settings, "replicas": rows}
        save_config(self.config, settings)
        self.settings = settings

    def provision(self, request, worker):
        identity = self.provisioners.get(request.identity)
        if not self.status_key or identity is None:
            raise ValueError("Bot Node requires a separate provisioning key and a Main status credential.")
        payload = {"node": request.node, "model": request.model, "role": request.bot_role,
                   "status_port": 18792, "gateway_port": 42618, "status_key": self.status_key}
        provisioner = replace(worker, identity=identity)
        try:
            out = subprocess.run(provisioner.provision_command(), input=json.dumps(payload) + "\n",
                                 text=True, capture_output=True, timeout=550, check=False)
            receipt = json.loads(out.stdout) if out.returncode == 0 else {}
        except (OSError, subprocess.TimeoutExpired, ValueError):
            receipt = {}
        if (receipt.get("node") != request.node or receipt.get("model") != request.model
                or receipt.get("role") != request.bot_role or receipt.get("bot_ready") is not True
                or receipt.get("status_port") != payload["status_port"]
                or receipt.get("gateway_port") != payload["gateway_port"]):
            raise ValueError("Bot setup did not finish. Check that the Node has the current Model Server package "
                             "and the provisioning key can run its installer.")
        token = receipt.get("gateway_key")
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~-]{24,256}", token):
            raise ValueError("The Bot Node did not return a valid gateway credential.")
        return receipt

    def add(self, value):
        request = Enrollment.parse(value)
        identity = self.identities.get(request.identity)
        if identity is None:
            raise ValueError("Choose an SSH identity already configured on Main.")
        key = scan_host_key(request.host, request.ssh_port)
        if key.fingerprint != request.fingerprint:
            raise ValueError("The observed SSH key differs from the trusted fingerprint.")
        with self.lock:
            rows = self.settings["replicas"]
            if len(rows) >= 64 or any(row["node"] == request.node for row in rows):
                raise Conflict("The Node ID is already in use or Main has reached its Node limit.")
            if request.worker_key in self.credentials:
                raise ValueError("Use a separate inference credential for this Node.")
            if any(row["model"] == request.model and row["revision"] != request.revision for row in rows):
                raise Conflict("This public model ID already belongs to a different deployment revision.")
            root = self.config.parent / (self.config.stem + "-nodes")
            root.mkdir(mode=0o700, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="candidate-", dir=root) as folder:
                candidate = Path(folder)
                pin = candidate / "known_hosts"
                private_file(pin, key.known_hosts_line())
                fields = {"host": request.host, "port": request.ssh_port, "user": request.user,
                          "identity_file": str(identity), "known_hosts_file": str(pin)}
                worker = SSHWorker.parse(fields, self.config.parent)
                prepared = self.prepare(request, worker)
                assistant = self.provision(request, worker) if request.mode == "bot" else None
                store = Path(tempfile.mkdtemp(prefix=request.node + "-", dir=root))
                stored_pin = store / "known_hosts"
                stored_key = store / "inference.key"
                private_file(stored_pin, key.known_hosts_line())
                private_file(stored_key, request.worker_key + "\n")
                fields["known_hosts_file"] = str(stored_pin.relative_to(self.config.parent))
                row = {"node": request.node, "model": request.model, "revision": request.revision,
                       "port": request.worker_port, "key_file": str(stored_key.relative_to(self.config.parent)),
                       "ssh": fields, "node_mode": request.mode, "location": request.location}
                if request.bot_role:
                    row["bot_role"] = request.bot_role
                if assistant:
                    bot_key = store / "bot-gateway.key"
                    private_file(bot_key, assistant["gateway_key"] + "\n")
                    fields.update(status_port=assistant["status_port"], assistant_port=assistant["gateway_port"])
                    row["assistant"] = {"bot": assistant["bot"], "version": assistant["version"],
                                        "role": request.bot_role, "compute": assistant["compute"]}
                    row["assistant_key_file"] = str(bot_key.relative_to(self.config.parent))
                next_settings = {**self.settings, "replicas": [*rows, row]}
                save_config(self.config, next_settings)
                self.settings = next_settings
                self.credentials.add(request.worker_key)
                self.commit_worker(request, SSHWorker.parse(fields, self.config.parent), prepared)
        return {"id": request.node, "model": request.model, "mode": request.mode, "context_window": prepared}
