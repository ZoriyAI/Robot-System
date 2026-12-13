"""Discover one SSH host key for an operator to verify before attaching a Node."""

from base64 import b64decode, b64encode
from binascii import Error as Base64Error
from dataclasses import dataclass
from hashlib import sha256
from ipaddress import ip_address
import subprocess


@dataclass(frozen=True)
class HostKey:
    address: str
    port: int
    wire: str

    @property
    def fingerprint(self):
        digest = sha256(b64decode(self.wire, validate=True)).digest()
        return "SHA256:" + b64encode(digest).decode("ascii").rstrip("=")

    def known_hosts_line(self):
        endpoint = self.address if self.port == 22 else f"[{self.address}]:{self.port}"
        return f"{endpoint} ssh-ed25519 {self.wire}\n"


def node_endpoint(address, port):
    if not isinstance(address, str) or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Enter a Node IP address and an SSH port between 1 and 65535.")
    host = ip_address(address.strip())
    if host.is_unspecified or host.is_multicast or getattr(host, "scope_id", None) is not None:
        raise ValueError("Choose a specific unicast Node address.")
    return host


def scan_host_key(address, port):
    host = node_endpoint(address, port)
    command = ["ssh-keyscan", f"-{host.version}", "-T", "5", "-p", str(port), "-t", "ed25519", str(host)]
    try:
        output = subprocess.run(command, capture_output=True, text=True, check=False, timeout=8)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Main could not read the Node SSH key. Check the IP and SSH port.") from error
    keys = set()
    for line in output.stdout.splitlines():
        fields = line.split()
        if len(fields) != 3 or fields[1] != "ssh-ed25519":
            continue
        blob = fields[2]
        try:
            decoded = b64decode(blob, validate=True)
        except Base64Error:
            continue
        if len(decoded) == 51 and decoded[:19] == b"\0\0\0\x0bssh-ed25519\0\0\0 ":
            keys.add(blob)
    if output.returncode != 0 or len(keys) != 1:
        raise ValueError("Main did not find a single Ed25519 host key. Check the Node SSH service.")
    return HostKey(str(host), port, keys.pop())
