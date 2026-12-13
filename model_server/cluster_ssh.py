"""Main-initiated OpenSSH forwards to a worker's private inference port."""

from dataclasses import dataclass
from http.client import HTTPConnection
from ipaddress import ip_address
from pathlib import Path
import re
import socket
import subprocess
from time import monotonic


def known_hosts_option(path):
    escaped = str(path).replace("%", "%%").replace("\\", "\\\\").replace('"', '\\"')
    return f'UserKnownHostsFile="{escaped}"'


@dataclass(frozen=True)
class SSHWorker:
    host: str
    user: str
    port: int
    identity: Path
    known_hosts: Path
    status_port: int | None = None
    assistant_port: int | None = None

    @classmethod
    def parse(cls, settings, directory):
        address = settings["host"]
        if not isinstance(address, str):
            raise ValueError("Enter the worker IP address as a string.")
        host = ip_address(address)
        user, port = settings["user"], settings.get("port", 22)
        if getattr(host, "scope_id", None) is not None or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.-]{0,63}", user):
            raise ValueError("Use an unscoped worker IP address and a valid SSH user.")
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("SSH port must be between 1 and 65535.")
        status_port = settings.get("status_port")
        if status_port is not None and (type(status_port) is not int or not 1024 <= status_port <= 65535):
            raise ValueError("Choose a Node status forward port between 1024 and 65535.")
        assistant_port = settings.get("assistant_port")
        if assistant_port is not None and (type(assistant_port) is not int or not 1024 <= assistant_port <= 65535):
            raise ValueError("Choose an assistant forward port between 1024 and 65535.")
        identity, known_hosts = ((directory / settings[name]).resolve(strict=True)
                                 for name in ("identity_file", "known_hosts_file"))
        if (not identity.is_file() or not known_hosts.is_file() or known_hosts.stat().st_size == 0
                or any(char in str(known_hosts) for char in "\r\n")):
            raise ValueError("Use an SSH identity file and a populated known-hosts file.")
        return cls(str(host), user, port, identity, known_hosts, status_port, assistant_port)

    def identity_args(self, flags):
        options = (
            "BatchMode=yes", "IdentitiesOnly=yes", "IdentityAgent=none",
            "StrictHostKeyChecking=yes", known_hosts_option(self.known_hosts),
            "GlobalKnownHostsFile=/dev/null", "UpdateHostKeys=no", "ExitOnForwardFailure=yes",
            "ConnectTimeout=6", "ServerAliveInterval=5", "ServerAliveCountMax=2",
            "ControlMaster=no", "PermitLocalCommand=no", "LogLevel=ERROR",
        )
        command = ["ssh", "-F", "/dev/null", flags]
        for option in options:
            command.extend(("-o", option))
        command += ["-i", str(self.identity).replace("%", "%%"), "-p", str(self.port), "-l", self.user]
        return command

    def provision_command(self):
        return self.identity_args("-T") + [self.host, "sudo", "-n", "/usr/bin/python3", "-B",
                                            "/opt/robot-model-server/bot_node.py", "install", "--paired"]

    def command(self, socket_path, worker_port, gateway_port):
        command = self.identity_args("-nNT") + ["-L", f"{socket_path}:127.0.0.1:{worker_port}"]
        if self.status_port:
            command += ["-R", f"127.0.0.1:{self.status_port}:127.0.0.1:{gateway_port}"]
        if self.assistant_port:
            command += ["-L", f"{socket_path.with_suffix('.bot')}:127.0.0.1:{self.assistant_port}"]
        command.append(self.host)
        return command


class UnixWorkerConnection(HTTPConnection):
    def __init__(self, path, port, timeout):
        super().__init__("127.0.0.1", port=port, timeout=timeout)
        self.endpoint = f"127.0.0.1:{port}"
        self.path = path

    def putrequest(self, *args, **kwargs):
        # Model Server accepts only an explicit loopback Host header, including the port.
        kwargs["skip_host"] = True
        super().putrequest(*args, **kwargs)
        self.putheader("Host", self.endpoint)

    def connect(self):
        if self.path is None:
            raise OSError("SSH worker has no channel.")
        channel = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            channel.settimeout(self.timeout)
            channel.connect(str(self.path))
        except OSError:
            channel.close()
            raise
        self.sock = channel


class ManagedTunnel:
    def __init__(self, worker, worker_port, socket_path, gateway_port):
        self.worker = worker
        self.worker_port = worker_port
        self.socket_path = socket_path
        self.gateway_port = gateway_port
        self.process = None
        self.path = None
        self.generation = 0
        self.retry_at = 0
        self.retry_delay = 2

    def refresh(self):
        if self.process is not None:
            if self.process.poll() is None:
                return
            self.close()
        now = monotonic()
        if now < self.retry_at:
            return
        self.retry_at = now + self.retry_delay
        self.retry_delay = min(self.retry_delay * 2, 30)
        self.generation += 1
        path = self.socket_path.with_suffix(f".{self.generation}.sock")
        try:
            self.process = subprocess.Popen(self.worker.command(path, self.worker_port, self.gateway_port),
                                            stdout=subprocess.DEVNULL)
        except OSError as error:
            print(f"Cluster SSH could not start for {self.worker.host}: {error.strerror}", flush=True)
            return
        self.path = path

    def verified(self):
        self.retry_delay = 2

    def close(self):
        path, self.path = self.path, None
        process, self.process = self.process, None
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if path is not None:
            path.unlink(missing_ok=True)
            if self.worker.assistant_port:
                path.with_suffix(".bot").unlink(missing_ok=True)
