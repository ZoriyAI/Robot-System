"""Run the project-scoped Main controller alongside other Studio workflows."""

import argparse
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
from threading import Event, Lock, Thread
from time import time

from model_server.cluster_enrollment import private_file, save_config
from model_server.cluster_gateway import serve

READY = re.compile(r"^Cluster gateway: http://127\.0\.0\.1:([1-9][0-9]{0,4})/v1$")
TICKET_SECONDS = 30


class StudioMain:
    def __init__(self, root):
        self.root = root
        self.lock = Lock()
        self.process = None
        self.owner = None
        self.port = None

    def configure(self):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.root.is_symlink() or self.root.stat().st_mode & 0o077:
            raise ValueError("main_private_workspace")
        path = self.root / "main.json"
        for name in ("operator.key", "client.key", "status.key"):
            key = self.root / name
            if not key.exists():
                private_file(key, secrets.token_urlsafe(32) + "\n")
            if key.is_symlink() or not key.is_file() or key.stat().st_mode & 0o077:
                raise ValueError("main_private_workspace")
        identity = self.root / "node-ed25519"
        if not identity.exists():
            try:
                subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(identity)],
                               check=True, timeout=8, capture_output=True)
            except (OSError, subprocess.SubprocessError) as error:
                raise ValueError("main_ssh_key_unavailable") from error
        tickets = self.root / "handoffs"
        tickets.mkdir(mode=0o700, exist_ok=True)
        if not path.exists():
            save_config(path, {"replicas": [], "client_key_file": "client.key", "status_key_file": "status.key",
                               "default_thinking": False,
                               "node_panel": {"operator_key_file": "operator.key", "identities": {"studio-node": identity.name},
                                              "background_jobs_file": "jobs.sqlite3", "handoff_dir": "handoffs"}})
        return path

    def open(self):
        with self.lock:
            if self.process is None or self.process.poll() is not None:
                self.close()
                self.start()
            ticket = secrets.token_urlsafe(32)
            digest = sha256(ticket.encode("ascii")).hexdigest()
            private_file(self.root / "handoffs" / f"{digest}.json",
                         json.dumps({"expires": int(time()) + TICKET_SECONDS}))
            return {"url": f"http://127.0.0.1:{self.port}/cluster/#studio={ticket}"}

    def start(self):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.root.is_symlink() or self.root.stat().st_mode & 0o077:
            raise ValueError("main_private_workspace")
        descriptor = os.open(self.root / "studio.lock", os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        self.owner = os.fdopen(descriptor, "w")
        try:
            try:
                fcntl.flock(self.owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
                raise ValueError("main_other_studio") from error
            config = self.configure()
            source = Path(__file__).resolve().parent
            process = subprocess.Popen([sys.executable, "-u", "-B", str(source / "studio_main.py"), str(config)],
                                       cwd=source, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, text=True)
            self.process = process
            signal_ready = Event()

            def read_startup():
                with process.stdout:
                    for line in process.stdout:
                        matched = READY.fullmatch(line.strip())
                        if matched:
                            self.port = int(matched[1])
                            signal_ready.set()
                signal_ready.set()

            Thread(target=read_startup, daemon=True, name="studio-main-ready").start()
            if not signal_ready.wait(5) or self.port is None or process.poll() is not None:
                raise ValueError("main_start_failed")
        except (ValueError, OSError):
            self.close()
            raise

    def close(self):
        process, self.process = self.process, None
        self.port = None
        if process is not None:
            process.stdin.close()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
        if self.owner is not None:
            self.owner.close()
            self.owner = None

    def shutdown(self):
        with self.lock:
            self.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    config = parser.parse_args().config

    def stop(_number, _frame):
        raise KeyboardInterrupt

    def wait_for_parent():
        sys.stdin.read()
        os.kill(os.getpid(), signal.SIGTERM)

    signal.signal(signal.SIGTERM, stop)
    Thread(target=wait_for_parent, name="studio-parent", daemon=True).start()
    try:
        serve(config, 0)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
