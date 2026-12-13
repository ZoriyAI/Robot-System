"""Manage a project-scoped MCP Node from Viewfinder Studio."""

import base64
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import platform
import secrets
import socket
import subprocess
import sys
from threading import Lock
from time import monotonic, sleep, time
from urllib.request import urlopen

from model_server.cluster_enrollment import private_file, save_config
from model_server.mcp_node import GATEWAY_DOWNLOAD, GATEWAY_VERSION, checked_gateway
from model_server.mcp_profile import MCPProfile


ROOT = Path(__file__).resolve().parent
ISSUER = "https://studio.robot-system.invalid"
AUDIENCE = "robot-system-studio-mcp"
PROJECT = "robot-system"
ROLE = "cluster-reviewer"
TOKEN_SECONDS = 8 * 60 * 60
INSTRUCTIONS = """# Cluster reviewer
Read the current Main skill before beginning work.
Check current nodes and measured context through the assigned MCP tools.
Return the evidence, result and any check that still needs attention.
"""
PROFILE_REVISION = 4
PROFILE_SKILLS = ("robot-system-main", "robot-system-agent", "team-memory", "github-review")
QUEUE_INSTRUCTIONS = INSTRUCTIONS + "For assigned queue work, read the Robot-System Agent Node skill.\n"
TEAM_INSTRUCTIONS = QUEUE_INSTRUCTIONS + "When the team library is available, use the Team Memory skill for approved context.\n"
REVIEW_INSTRUCTIONS = TEAM_INSTRUCTIONS + "When a review requires GitHub checks, use the GitHub review skill and verify the exact commit.\n"


def encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def demand_private_directory(root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if root.is_symlink() or root.stat().st_mode & 0o077:
        raise ValueError("mcpPrivateFolder")


def free_loopback_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class StudioMCPNode:
    def __init__(self, root, main):
        self.root = root
        self.main = main
        self.process = None
        self.settings = None
        self.python = None
        self.receipt = None
        self.lock = Lock()

    def executable(self):
        supplied = os.environ.get("ROBOT_SYSTEM_AGENTGATEWAY")
        if supplied:
            return checked_gateway(Path(supplied).resolve(strict=True))
        binary = self.root / f"agentgateway-{GATEWAY_VERSION}"
        if not binary.exists():
            partial = self.root / ("download-" + secrets.token_hex(8))
            with urlopen(GATEWAY_DOWNLOAD, timeout=35) as response, partial.open("xb") as output:
                total = 0
                while chunk := response.read(1024 * 1024):
                    total += len(chunk)
                    if total > 128 * 1024 * 1024:
                        raise ValueError("mcpGatewayInstall")
                    output.write(chunk)
            partial.chmod(0o700)
            checked_gateway(partial)
            partial.replace(binary)
        return checked_gateway(binary)

    def python_with_sdk(self, log):
        try:
            if version("mcp") == "2.3.0":
                return Path(sys.executable)
        except PackageNotFoundError:
            pass
        if sys.version_info[:2] != (3, 12):
            raise ValueError("mcpPythonSetup")
        environment = self.root / "python"
        python = environment / "bin" / "python"
        if not python.exists():
            self.run([sys.executable, "-B", "-m", "venv", str(environment)], log, "mcpPythonSetup")
        if subprocess.run([python, "-B", "-c", 'from importlib.metadata import version; assert version("mcp") == "2.3.0"'],
                          stdout=log, stderr=log, timeout=8).returncode:
            self.run([python, "-B", "-m", "pip", "--disable-pip-version-check", "install",
                      "--require-hashes", "--only-binary", ":all:", "-r", str(ROOT / "requirements-mcp-linux-x86_64.lock")],
                     log, "mcpPythonSetup", timeout=110)
        return python

    @staticmethod
    def run(command, log, error, timeout=25, **options):
        try:
            return subprocess.run(command, cwd=ROOT, check=True, timeout=timeout, stderr=log, **options)
        except (OSError, subprocess.SubprocessError) as cause:
            raise ValueError(error) from cause

    def profile(self):
        skills = [(name, (ROOT / ".opencode" / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))
                  for name in PROFILE_SKILLS]
        entries = [{"name": name, "revision": 1, "sha256": sha256(body.encode()).hexdigest()}
                   for name, body in skills]
        manifest = {"schema_version": 1, "project": PROJECT, "role": ROLE, "revision": PROFILE_REVISION,
                    "instructions_sha256": sha256(REVIEW_INSTRUCTIONS.encode()).hexdigest(), "skills": entries}
        for directory, revision, instructions in (("profile", 1, INSTRUCTIONS), ("profile-r2", 2, QUEUE_INSTRUCTIONS),
                                                   ("profile-r3", 3, TEAM_INSTRUCTIONS)):
            legacy = self.root / directory
            legacy_manifest = legacy / "manifest.json"
            if legacy_manifest.exists() or legacy.is_symlink() or legacy_manifest.is_symlink():
                demand_private_directory(legacy)
                installed = MCPProfile.load(legacy)
                expected = sorted(entries[:revision], key=lambda entry: entry["name"])
                if (installed.project != PROJECT or installed.role != ROLE or installed.revision != revision
                        or installed.instructions_digest != sha256(instructions.encode()).hexdigest()
                        or [skill.describe() for skill in installed.skills] != expected):
                    return legacy
        profile = self.root / f"profile-r{PROFILE_REVISION}"
        demand_private_directory(profile)
        target = profile / "manifest.json"
        if not target.exists():
            files = [(profile / "AGENTS.md", REVIEW_INSTRUCTIONS)]
            demand_private_directory(profile / "skills")
            for name, body in skills:
                directory = profile / "skills" / name
                demand_private_directory(directory)
                files.append((directory / "SKILL.md", body))
            for path, data in files:
                if path.is_symlink():
                    raise ValueError("mcpProfileChanged")
                if path.exists():
                    if path.read_bytes() != data.encode("utf-8"):
                        raise ValueError("mcpProfileChanged")
                else:
                    private_file(path, data)
            private_file(target, json.dumps(manifest))
        return profile

    def verification_keys(self, log):
        private = self.root / "signing.key"
        if not private.exists():
            result = self.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048"],
                              log, "mcpKeySetup", stdout=subprocess.PIPE)
            private_file(private, result.stdout.decode("ascii"))
        if private.is_symlink() or not private.is_file() or private.stat().st_mode & 0o077:
            raise ValueError("mcpPrivateFolder")
        public = self.root / "verification.json"
        if not public.exists():
            result = self.run(["openssl", "rsa", "-in", private, "-noout", "-modulus"], log,
                              "mcpKeySetup", stdout=subprocess.PIPE)
            modulus = result.stdout.decode("ascii").strip().removeprefix("Modulus=")
            save_config(public, {"keys": [{"kty": "RSA", "kid": "studio", "alg": "RS256", "use": "sig",
                                            "n": encode(bytes.fromhex(modulus)), "e": "AQAB"}]})
        return public

    def create_token(self, log):
        issued = int(time())
        claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": "studio-local-reviewer", "iat": issued,
                  "exp": issued + TOKEN_SECONDS, "project": PROJECT, "role": ROLE, "cluster_read": True}
        header = encode(b'{"alg":"RS256","kid":"studio"}')
        value = f"{header}.{encode(json.dumps(claims).encode())}"
        private = self.root / "signing.key"
        with private.open("rb") as key:
            # Use the file path for OpenSSL while keeping the private key out of the token or log.
            result = self.run(["openssl", "dgst", "-sha256", "-sign", f"/proc/self/fd/{key.fileno()}"],
                              log, "mcpKeySetup", stdout=subprocess.PIPE, input=value.encode(),
                              pass_fds=(key.fileno(),))
        return f"{value}.{encode(result.stdout)}", claims["exp"]

    def inspect(self, log):
        token, _ = self.create_token(log)
        result = self.run([self.python, "-B", "-m", "model_server.mcp_node_probe", self.settings],
                          log, "mcpCheckFailed", stdout=subprocess.PIPE, input=(token + "\n").encode())
        self.receipt = json.loads(result.stdout)
        return {**self.receipt, "url": f"http://127.0.0.1:{self.port}/mcp"}

    def start(self):
        with self.lock:
            if platform.system() != "Linux" or platform.machine() != "x86_64":
                raise ValueError("mcpLinuxSetup")
            demand_private_directory(self.root)
            with (self.root / "node.log").open("ab") as log:
                if self.process is not None and self.process.poll() is None:
                    return self.inspect(log)
                try:
                    gateway = self.executable()
                except (OSError, ValueError) as cause:
                    raise ValueError("mcpGatewayInstall") from cause
                self.python = self.python_with_sdk(log)
                profile = self.profile()
                jwks = self.verification_keys(log)
                main_port, main_status_key = self.main.status_connection()
                self.port = free_loopback_port()
                self.settings = self.root / "node.json"
                save_config(self.settings, {"gateway_binary": str(gateway), "profile": str(profile),
                    "main_port": main_port, "main_status_key": str(main_status_key), "port": self.port,
                    "issuer": ISSUER, "audience": AUDIENCE, "jwks": str(jwks)})
                self.process = subprocess.Popen([self.python, "-B", "-m", "model_server.mcp_node", self.settings],
                    cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
                try:
                    deadline = monotonic() + 8
                    while self.process.poll() is None and monotonic() < deadline:
                        try:
                            with socket.create_connection(("127.0.0.1", self.port), timeout=0.25):
                                return self.inspect(log)
                        except OSError:
                            sleep(0.12)
                    raise ValueError("mcpNodeStartFailed")
                except (ValueError, OSError):
                    self.close()
                    raise

    def status(self):
        with self.lock:
            if self.process is None or self.process.poll() is not None or self.receipt is None:
                return {"node": None}
            return {"node": {**self.receipt, "url": f"http://127.0.0.1:{self.port}/mcp"}}

    def connection(self):
        with self.lock:
            if self.process is None or self.process.poll() is not None or self.receipt is None:
                raise ValueError("mcpNodeNotReady")
            with (self.root / "node.log").open("ab") as log:
                token, expires_at = self.create_token(log)
            return {"url": f"http://127.0.0.1:{self.port}/mcp", "token": token, "expires_at": expires_at}

    def close(self):
        process, self.process = self.process, None
        self.receipt = None
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(6)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    def stop(self):
        with self.lock:
            self.close()
            return {"stopped": True}
