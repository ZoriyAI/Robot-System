"""Manage an opt-in Team Memory vault in its own Basic Memory volume."""

from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import socket

from model_server.cluster_enrollment import private_file, save_config
from .manager import valid_port


SERVICE = "team-memory"
PROBE = Path(__file__).with_name("team_memory_probe.py")
MAX_NOTE_BYTES = 12000
NOTE_PATH = re.compile(r"approved/[a-f0-9]{64}\.md")


def note_content(title, body):
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 140 or not title.strip().isprintable():
        raise ValueError("teamMemoryTitleInvalid")
    if not isinstance(body, str) or not body.strip() or any(ord(char) < 32 and char not in "\r\n\t" for char in body):
        raise ValueError("teamMemoryNoteInvalid")
    markdown = body.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    text = f"# {title.strip()}\n\n{markdown}\n"
    if len(text.encode("utf-8")) > MAX_NOTE_BYTES:
        raise ValueError("teamMemoryNoteInvalid")
    digest = sha256(text.encode("utf-8")).hexdigest()
    return text, digest, f"approved/{digest}.md"


def verify_approved_note(path, record):
    """Verify both the stored-byte checksum and the approved Markdown identity."""
    if not isinstance(path, str) or not NOTE_PATH.fullmatch(path):
        raise ValueError("teamMemoryReferenceInvalid")
    content = record.get("content") if isinstance(record, dict) else None
    if (not isinstance(content, str) or not content.startswith("---\n")
            or record.get("file_path") != path or not isinstance(record.get("title"), str)):
        raise ValueError("Team Memory did not return this approved note.")
    _, separator, markdown = content.partition("\n---\n\n")
    digest = sha256(markdown.encode("utf-8")).hexdigest()
    checksum = sha256(content.encode("utf-8")).hexdigest()
    if not separator or path != f"approved/{digest}.md" or record.get("checksum") != checksum:
        raise ValueError("Team Memory could not verify the note's stored bytes.")
    return {"reference": path, "title": record["title"], "body_sha256": digest, "checksum": checksum,
            "content": markdown}


class TeamMemory:
    def __init__(self, node):
        self.node = node
        self.settings = node.root / "team-memory.json"

    def config(self, initial_port=None):
        config = self.node.load()
        if self.settings.is_symlink():
            raise ValueError("Use an owner-only Team Memory configuration.")
        if self.settings.exists():
            if not self.settings.is_file() or self.settings.stat().st_mode & 0o077:
                raise ValueError("Use an owner-only Team Memory configuration.")
            settings = json.loads(self.settings.read_text())
            if not isinstance(settings, dict) or set(settings) != {"port"}:
                raise ValueError("The Team Memory settings are invalid.")
            port = settings["port"]
        else:
            port = initial_port
        if not valid_port(port) or port == config["task_port"]:
            raise ValueError("Choose a separate local port for Team Memory.")
        return {**config, "team_memory_port": port}

    def show(self, config, running):
        return {"configured": True, "running": running, "port": config["team_memory_port"],
                "project": "team"}

    def status(self):
        if not self.settings.exists() and not self.settings.is_symlink():
            return {"configured": False, "running": False}
        config = self.config()
        container = self.node.compose(config, ["--profile", SERVICE, "ps", "--status", "running", "-q", SERVICE],
                                      limit=8).strip()
        if not re.fullmatch(r"[a-f0-9]{12,64}", container):
            return self.show(config, False)
        try:
            with socket.create_connection(("127.0.0.1", config["team_memory_port"]), timeout=0.5):
                running = True
        except OSError:
            running = False
        return self.show(config, running)

    def start(self, port):
        with self.node.locked():
            config = self.config(port)
            key = self.node.root / "team-memory.key"
            if not key.exists() and not key.is_symlink():
                private_file(key, secrets.token_urlsafe(32) + "\n")
            self.node.read_key("team-memory")
            if not self.settings.exists():
                save_config(self.settings, {"port": config["team_memory_port"]})
            self.node.compose(config, ["up", "--detach", "--wait", "--wait-timeout", "180",
                                       "--pull", "missing", SERVICE], limit=360)
            result = self.node.compose(config, ["exec", "-T", SERVICE, "python", "-"],
                                       limit=20, stdin=PROBE.read_text())
            if json.loads(result) != {"project": "team", "read_only": True, "requires_credential": True} or not self.status()["running"]:
                raise ValueError("Team Memory did not verify its read-only service.")
            return self.show(config, True)

    def stop(self):
        with self.node.locked():
            config = self.config()
            self.node.compose(config, ["--profile", SERVICE, "stop", "--timeout", "15", SERVICE], limit=45)
            return self.show(config, False)

    def _read(self, config, path):
        if not isinstance(path, str) or not NOTE_PATH.fullmatch(path):
            raise ValueError("teamMemoryReferenceInvalid")
        result = self.node.compose(
            config, ["exec", "-T", SERVICE, "basic-memory", "tool", "read", path,
                     "--project", "team", "--local", "--json"], limit=30,
        )
        record = json.loads(result)
        return verify_approved_note(path, record)

    def read(self, path):
        with self.node.locked():
            return self._read(self.config(), path)

    def publish(self, title, body):
        content, _, path = note_content(title, body)
        with self.node.locked():
            config = self.config()
            error = None
            try:
                self.node.compose(
                    config, ["exec", "-T", "-e", "BASIC_MEMORY_READ_ONLY=false", "-e", "BASIC_MEMORY_INDEX_CHANGES=false",
                             SERVICE, "basic-memory", "tool", "write", "--identifier", path, "--title", title.strip(),
                             "--project", "team", "--local", "--json"],
                    limit=40, stdin=content,
                )
            except ValueError as cause:
                error = cause
            try:
                result = self._read(config, path)
            except ValueError:
                if error is not None:
                    raise error
                raise
            if result["content"] != content:
                raise ValueError("Team Memory returned different note content.")
            return result
