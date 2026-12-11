"""Run the local Viewfinder installer and Robot X workspace."""

import argparse
from collections import deque
from datetime import datetime, timezone
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
import codecs
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from urllib.request import urlopen
import webbrowser

from install import VMWARE_IMAGE
from boot_kernel import project_state_path
from vm_smoke import FIRMWARE, IMAGE, ROOT, checked_image

RUNS = ROOT / ".runs"
ASSETS = ROOT / "studio_web"
UBUNTU_IMAGES = {
    "qemu": (ROOT / ".images" / IMAGE, "https://cloud-images.ubuntu.com/minimal/releases/noble/release/"),
    "vmware": (ROOT / ".images" / "vmware" / VMWARE_IMAGE, "https://cloud-images.ubuntu.com/noble/current/"),
}
JOB_ID = re.compile(r"studio-\d{8}T\d{12}Z")
COMMANDS = {
    "status": "status", "task": "task-add", "done": "done",
    "note": "remember", "save": "checkpoint", "timer": "ticks", "isolation": "probe",
}
WRITES = {"task", "done", "note", "save"}
FILES = {
    "/": (ASSETS / "index.html", "text/html; charset=utf-8"),
    "/studio.css": (ASSETS / "studio.css", "text/css; charset=utf-8"),
    "/studio.js": (ASSETS / "studio.js", "text/javascript; charset=utf-8"),
    "/favicon.ico": (ROOT / "presentation" / "favicon.ico", "image/x-icon"),
    "/benchmarks.json": (ROOT / "docs" / "CPU-TRAINING-RESULTS.json", "application/json"),
    "/benchmarks.csv": (ROOT / "docs" / "CPU-LORA.csv", "text/csv; charset=utf-8"),
}
ROBOT_BUILD = ("gcc", "ld", "objcopy", "qemu-img")
QEMU_RUN = ("qemu-system-x86_64", "nice")


def diagnostics():
    available = None
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        match = re.search(r"^MemAvailable:\s+(\d+)", meminfo.read_text(), re.M)
        if match:
            available = int(match[1]) * 1024
    images = ROOT / ".images"
    return {
        "platform": f"{platform.system()} {platform.machine()}",
        "supported": platform.system() == "Linux" and platform.machine() == "x86_64",
        "tools": {name: bool(shutil.which(name)) for name in (
            "gcc", "ld", "objcopy", "qemu-system-x86_64",
            "qemu-img", "xorriso", "nice", "uv",
        )},
        "firmware": all((FIRMWARE / name).is_file() for name in ("OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd")),
        "kvm": os.access("/dev/kvm", os.R_OK | os.W_OK),
        "available_bytes": available,
        "free_disk_bytes": shutil.disk_usage(ROOT).free,
        "cpus": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
        "qemu_image": (images / IMAGE).is_file() and (images / "SHA256SUMS").is_file(),
        "vmware_image": (images / "vmware" / VMWARE_IMAGE).is_file()
        and (images / "vmware" / "SHA256SUMS").is_file(),
    }


def integer(data, key, low, high):
    value = data.get(key)
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key}: {low}–{high}")
    return str(value)


def input_file(data, key, suffix):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > 4096:
        raise ValueError(f"{key}: invalid local path")
    if not value.strip():
        return None
    path = Path(value.strip()).expanduser()
    path = (ROOT / path).resolve()
    if path.suffix.lower() != suffix or not path.is_file():
        raise ValueError(f"{key}: choose an existing {suffix} file")
    return str(path)


def image_integrity(path):
    try:
        checked_image(path)
    except (OSError, ValueError):
        return False
    return True


@lru_cache(maxsize=12)
def cached_image_integrity(path, signature):
    return image_integrity(path)


def preflight(data, host=None, recheck=False):
    host = host or diagnostics()
    problems = []

    def add(code, message):
        problems.append({"code": code, "message": message})

    kind = data.get("kind")
    if kind not in ("robot-install", "robot-iso", "robot-import", "robot-workspace",
                    "robot-grow", "robot-checklist", "training", "simulation", "ubuntu"):
        raise ValueError("Unknown Studio operation")
    if not host["supported"]:
        add("platform", "Эта версия Studio проверена на Linux x86-64.")
    if host["free_disk_bytes"] <= 0:
        add("disk", "На диске проекта закончилось свободное место.")
    training_run = kind == "training" and data.get("run") is True
    live_vm = kind in ("robot-workspace", "simulation") or training_run
    required = set(QEMU_RUN if live_vm else ())
    if kind in ("robot-install", "robot-iso") or (kind == "robot-workspace" and not data.get("prepared")):
        required.update(ROBOT_BUILD)
    if kind in ("robot-iso", "robot-import", "training", "simulation"):
        required.add("xorriso")
    if kind in ("training", "simulation"):
        required.add("qemu-img")
    if kind == "simulation" and data.get("integrated") is True:
        required.update(ROBOT_BUILD)
        if find_spec("mcp") is None:
            required.add("uv")
    missing = sorted(name for name in required if not host["tools"].get(name))
    if missing:
        add("tools", "Установите необходимые команды: " + ", ".join(missing) + ".")
    if live_vm:
        if not host["firmware"]:
            add("firmware", "Не найдена прошивка OVMF для запуска UEFI-гостя.")
        if not host["kvm"]:
            add("kvm", "Нет доступа к /dev/kvm. Проверьте виртуализацию и права пользователя.")
        ram = 256 * 1024**2 if kind == "robot-workspace" else 1024**3
        if training_run:
            try:
                ram = (int(integer(data, "ram", 2, 1024)) + 2) * 1024**3
                cpus = int(integer(data, "cpus", 1, 256))
                if host["cpus"] is not None and cpus > host["cpus"]:
                    add("cpu", "Запрошено больше vCPU, чем доступно Studio.")
            except ValueError:
                add("configuration", "Проверьте значения RAM и vCPU.")
        if host["available_bytes"] is None or host["available_bytes"] < ram:
            add("ram", "Не подтверждён объём свободной RAM для выбранного запуска.")
    if kind in ("training", "simulation"):
        hypervisor = data.get("hypervisor", "qemu")
        if not isinstance(hypervisor, str) or hypervisor not in UBUNTU_IMAGES:
            add("hypervisor", "Выберите QEMU или VMware.")
        else:
            try:
                override = input_file(data, "image", ".img") if kind == "training" else None
                image = Path(override) if override else UBUNTU_IMAGES[hypervisor][0]
                sums = image.with_name("SHA256SUMS")
                if not image.is_file():
                    add("image", "Укажите образ Ubuntu или нажмите «Получить и проверить Ubuntu».")
                elif not sums.is_file():
                    add("image_manifest", "Положите SHA256SUMS из того же выпуска рядом с образом Ubuntu.")
                else:
                    signature = tuple((info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)
                                      for info in (image.stat(), sums.stat()))
                    verified = image_integrity(image) if recheck else cached_image_integrity(image, signature)
                    if not verified:
                        add("image_checksum", "SHA-256 образа Ubuntu расходится с SHA256SUMS.")
            except (OSError, ValueError):
                add("image", "Не удалось прочитать указанный файл образа Ubuntu.")
    if training_run:
        try:
            if data.get("hypervisor") != "qemu" or not input_file(data, "payload", ".iso"):
                add("payload", "Для обучения выберите QEMU и подготовленный ISO LoRA.")
        except ValueError:
            add("payload", "Не найден указанный ISO LoRA.")
    if kind == "robot-import":
        try:
            if not input_file(data, "image", ".iso"):
                add("iso", "Укажите путь к ISO Robot X.")
        except ValueError:
            add("iso", "Указанный ISO Robot X не найден.")
    return {"ready": not problems, "problems": problems}


class PreflightBlocked(ValueError):
    def __init__(self, report):
        self.report = report


def saved_state(session):
    if not isinstance(session, str) or not JOB_ID.fullmatch(session):
        raise ValueError("Select a saved Robot X session")
    saved = RUNS / session / "state-path.txt"
    if not saved.is_file():
        raise ValueError("This session has no saved state disk")
    return project_state_path(Path(saved.read_text().strip()))


def write_checklist(instructions, workdir):
    if not isinstance(instructions, str):
        raise ValueError("Enter a checklist")
    tasks = [task.strip() for task in instructions.splitlines() if task.strip()]
    if not tasks or len(tasks) > 20 or any(not task.isprintable() or len(task.encode()) > 119 for task in tasks):
        raise ValueError("Use up to 20 plain-text lines of 119 UTF-8 bytes each")
    path = workdir / "checklist.md"
    path.write_text("".join(f"- [ ] {task}\n" for task in tasks), encoding="utf-8")
    return str(path)


def launch_spec(data, workdir):
    kind = data.get("kind")
    if kind not in ("robot-install", "robot-iso", "robot-import", "robot-workspace",
                    "robot-grow", "robot-checklist", "training", "simulation", "ubuntu"):
        raise ValueError("Unsupported operation")
    command = [sys.executable, "-u", "-B"]
    if kind in ("robot-install", "robot-iso", "robot-workspace"):
        interactive = kind == "robot-workspace"
        command += {
            "robot-workspace": ["boot_kernel.py", "--interactive"],
            "robot-install": ["install.py", "robot-x"],
            "robot-iso": ["build_iso.py"],
        }[kind]
        session = data.get("session", "")
        instructions = data.get("instructions", "")
        prepared = data.get("prepared", "")
        if not all(isinstance(value, str) for value in (session, instructions, prepared)):
            raise ValueError("Invalid Robot X session or checklist")
        if session and (not interactive or instructions or not JOB_ID.fullmatch(session)):
            raise ValueError("Select a previous session or enter a new checklist")
        if session:
            disk = saved_state(session)
            if (disk.parent / "vm-ready").is_file():
                prepared = disk.parent.name
            else:
                command += ["--state-disk", str(disk)]
        if prepared:
            if (not interactive or instructions or not re.fullmatch(r"iso-\d{8}T\d{12}Z", prepared)
                    or not (RUNS / prepared / "vm-ready").is_file()):
                raise ValueError("Expected Robot X disks prepared from a verified ISO")
            command += ["--prepared-vm", str(RUNS / prepared)]
        if instructions:
            command += ["--instructions", write_checklist(instructions, workdir)]
    elif kind in ("robot-grow", "robot-checklist"):
        disk = saved_state(data.get("session"))
        command += ["boot_kernel.py"]
        if kind == "robot-grow":
            command += ["--grow-state", str(disk)]
        else:
            command += ["--import-checklist", str(disk), "--instructions",
                        write_checklist(data.get("instructions"), workdir)]
    elif kind == "robot-import":
        image = input_file(data, "image", ".iso")
        if not image:
            raise ValueError("Choose a Robot X ISO file")
        command += ["build_iso.py", "--import-iso", image]
    elif kind == "ubuntu":
        hypervisor = data.get("hypervisor")
        if hypervisor not in UBUNTU_IMAGES:
            raise ValueError("Choose QEMU or VMware")
        command += ["studio.py", "--fetch-ubuntu", hypervisor, "--workdir", str(workdir)]
    elif kind == "training":
        hypervisor = data.get("hypervisor")
        run = data.get("run", False)
        if hypervisor not in ("qemu", "vmware") or type(run) is not bool:
            raise ValueError("Choose QEMU or VMware")
        image = input_file(data, "image", ".img")
        payload = input_file(data, "payload", ".iso")
        if run and (not payload or hypervisor != "qemu"):
            raise ValueError("Training execution requires QEMU and a prepared LoRA ISO")
        command += ["install.py", "training-vm", "--hypervisor", hypervisor,
                    "--ram-gib", integer(data, "ram", 2, 1024),
                    "--vcpus", integer(data, "cpus", 1, 256),
                    "--disk-gib", integer(data, "disk", 4, 4096)]
        if image:
            command += ["--ubuntu-image", image]
        if payload:
            command += ["--lora-payload", payload]
        if run:
            command += ["--run"]
    else:
        local_model = data.get("model", False)
        integrated = data.get("integrated", False)
        if type(local_model) is not bool or type(integrated) is not bool:
            raise ValueError("Invalid simulation options")
        command += ["vm_smoke.py"]
        if local_model:
            command.append("--ollama")
        if integrated:
            command.append("--integrated")
    return kind, command


def fetch_ubuntu(hypervisor, workdir):
    standard, base = UBUNTU_IMAGES[hypervisor]
    if standard.is_file() and standard.with_name("SHA256SUMS").is_file():
        digest = checked_image(standard)
        target = standard
    else:
        folder = workdir / "ubuntu"
        folder.mkdir(mode=0o700)
        target = folder / standard.name
        for name, max_size in (("SHA256SUMS", 256 * 1024), (standard.name, 2 * 1024**3)):
            print(f"Downloading {name} from Ubuntu", flush=True)
            with urlopen(base + name, timeout=45) as source, (folder / name).open("xb") as output:
                length = 0
                while chunk := source.read(1024 * 1024):
                    length += len(chunk)
                    if length > max_size:
                        raise ValueError(f"Unexpected image size reported for {name}")
                    output.write(chunk)
        digest = checked_image(target)
    print(f"Verified Ubuntu SHA256: {digest}", flush=True)
    print(f"Verified Ubuntu image: {target}", flush=True)


class Job:
    SHUTDOWN_SIGNALS = ((signal.SIGINT, 0.8), (signal.SIGTERM, 0.8), (signal.SIGKILL, 1.2))
    GUEST_GRACE_SECONDS = 2

    def __init__(self, workdir, kind, command):
        self.workdir = workdir
        self.kind = kind
        self.output = deque()
        self.output_chars = 0
        self.lock = threading.RLock()
        self.artifacts = None
        self.image = None
        self.prepared = None
        self.ready = False
        self.busy = False
        self.refresh = True
        self.collecting = None
        self.snapshot = []
        self.feedback = ""
        self.exit_requested = False
        self.guest_exited = False
        self.finished = False
        self.exit_code = None
        self.cancellation = None
        self.cancel_worker = None
        self.process = subprocess.Popen(
            command, cwd=ROOT, stdin=subprocess.PIPE if kind == "robot-workspace" else subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
            env={**os.environ, "ROBOT_STUDIO_JOB": "1"},
        )
        self.reader = threading.Thread(target=self.collect, daemon=True)
        self.reader.start()

    def collect(self):
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        pending = ""
        try:
            with self.process.stdout as source, (self.workdir / "job.log").open("xb") as log:
                while chunk := source.read1(4096):
                    log.write(chunk)
                    log.flush()
                    value = decoder.decode(chunk)
                    with self.lock:
                        self.output.append(value)
                        self.output_chars += len(value)
                        while self.output_chars - len(self.output[0]) >= 48000:
                            self.output_chars -= len(self.output.popleft())
                        lines = (pending + value).split("\n")
                        pending = lines.pop()[-8192:]
                        for line in lines:
                            self.inspect_line(line.rstrip("\r"))
                        if pending == "robot> " and self.ready:
                            self.busy = False
                            if self.refresh and self.cancellation is None:
                                self.refresh = False
                                self.write("status")
        finally:
            if self.process.stdin:
                self.process.stdin.close()
            code = self.process.wait()
            with self.lock:
                self.exit_code = code
                self.finished = True

    def inspect_line(self, line):
        prefix, _, path = line.partition(": ")
        if prefix in ("Kernel artifacts", "VM artifacts", "Run artifacts", "ISO artifacts") and path:
            candidate = Path(path).resolve()
            if candidate.is_relative_to(RUNS) and candidate.is_dir():
                self.artifacts = candidate
        if prefix == "Installed VM disks" and self.kind == "robot-import":
            candidate = Path(path).resolve()
            if candidate == self.artifacts:
                self.prepared = candidate.name
        if prefix == "Guest state disk" and self.kind in ("robot-workspace", "robot-grow", "robot-checklist", "simulation"):
            candidate = Path(path).resolve()
            if candidate.is_relative_to(RUNS) and candidate.name == "state.img":
                (self.workdir / "state-path.txt").write_text(str(candidate))
        if prefix == "Verified Ubuntu image" and self.kind == "ubuntu":
            candidate = Path(path).resolve()
            if candidate.is_relative_to(ROOT) and candidate.is_file():
                self.image = str(candidate)
        if line == "ROBOT_CONSOLE_READY":
            self.ready = True
        if line == "ROBOT_USER_EXIT status=0" and self.exit_requested and not self.guest_exited:
            self.guest_exited = True
            self.interrupt()
        if line == "ROBOT_WORKSPACE_BEGIN":
            self.collecting = []
        elif line == "ROBOT_WORKSPACE_END" and self.collecting is not None:
            self.snapshot, self.collecting = self.collecting, None
        elif self.collecting is not None:
            self.collecting.append(line)
        elif (line.startswith(("saved #", "ticks: ", "probe: ", "state "))
              or line in ("already done", "unknown task", "text required")):
            self.feedback = line

    def interrupt(self, sig=signal.SIGINT):
        try:
            os.killpg(self.process.pid, sig)
        except ProcessLookupError:
            pass

    def status(self):
        with self.lock:
            if self.cancellation is not None:
                if not (self.cancellation["complete"] and self.finished):
                    return "cancelling"
                return "cancelled" if self.cancellation["group_stopped"] else "error"
            if not self.finished:
                return "running"
            return "done" if self.exit_code == 0 or self.guest_exited else "error"

    def group_alive(self):
        if self.process.poll() is None:
            return True
        # An orphaned zombie still counts as a process group to killpg(0).
        for entry in Path("/proc").iterdir():
            if not entry.name.isdecimal():
                continue
            try:
                fields = (entry / "stat").read_text().rsplit(") ", 1)[1].split()
                if int(fields[2]) == self.process.pid and fields[0] not in ("Z", "X"):
                    return True
            except (OSError, ValueError, IndexError):
                continue
        return False

    def wait_group(self, seconds):
        deadline = time.monotonic() + seconds
        while self.group_alive():
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.04)
        return True

    def cancel(self, reason="requested_by_user"):
        with self.lock:
            if self.finished or self.cancellation is not None:
                return
            graceful = self.kind == "robot-workspace" and self.ready and not self.busy and not self.exit_requested
            self.cancellation = {"reason": reason, "guest_exit_requested": graceful,
                                 "signals": [], "complete": False, "group_stopped": False}
            if graceful:
                self.exit_requested = True
                try:
                    self.write("exit")
                except OSError:
                    graceful = False
            self.cancel_worker = threading.Thread(target=self.cancel_group, args=(graceful,), daemon=True)
            self.cancel_worker.start()

    def cancel_group(self, graceful):
        if graceful:
            self.wait_group(self.GUEST_GRACE_SECONDS)
        for sig, seconds in self.SHUTDOWN_SIGNALS:
            if not self.group_alive():
                break
            with self.lock:
                self.cancellation["signals"].append(sig.name)
            self.interrupt(sig)
            if self.wait_group(seconds):
                break
        stopped = not self.group_alive()
        if stopped:
            self.reader.join(timeout=1)
        with self.lock:
            self.cancellation.update(complete=True, group_stopped=stopped)
            receipt = {**self.cancellation, "exit_code": self.exit_code, "guest_exited": self.guest_exited}
            (self.workdir / "job-cancellation.json").write_text(json.dumps(receipt, indent=2) + "\n")

    def send(self, operation, value):
        with self.lock:
            if (self.finished or self.cancellation is not None or self.kind != "robot-workspace"
                    or not self.ready or self.busy or self.exit_requested):
                raise ValueError("Wait for the Robot X console to be ready")
            if operation == "stop":
                command = "exit"
                self.exit_requested = True
                threading.Timer(5, self.stop_if_stalled).start()
            elif isinstance(operation, str) and operation in COMMANDS:
                prefix = COMMANDS[operation]
                if operation in WRITES:
                    if not isinstance(value, str) or not value.strip() or not value.isprintable():
                        raise ValueError("Enter a single line of plain text")
                    value = value.strip()
                    if operation == "done" and not re.fullmatch(r"[1-9][0-9]{0,3}", value):
                        raise ValueError("Enter the positive number shown next to the task")
                    command = f"{prefix} {value}"
                    if len(command.encode()) > 119:
                        raise ValueError(f"Use at most {119 - len(prefix) - 1} UTF-8 bytes")
                    self.refresh = True
                else:
                    command = prefix
            else:
                raise ValueError("Unknown Robot X action")
            try:
                self.write(command)
            except OSError as error:
                self.busy = False
                raise ValueError("The guest console closed") from error

    def write(self, command):
        self.busy = True
        self.process.stdin.write((command + "\r").encode())
        self.process.stdin.flush()

    def stop_if_stalled(self):
        with self.lock:
            if not self.finished and not self.guest_exited:
                self.interrupt()

    def view(self):
        with self.lock:
            return {
                "id": self.workdir.name, "kind": self.kind, "status": self.status(),
                "guest_ready": self.ready and not self.busy and not self.finished and self.cancellation is None,
                "guest_exited": self.guest_exited, "snapshot": self.snapshot, "feedback": self.feedback,
                "exit_code": self.exit_code, "output": "".join(self.output)[-48000:],
                "artifacts": str(self.artifacts or self.workdir),
                "log": str(self.workdir / "job.log"),
                "result": self.result_path() is not None, "progress": self.progress(), "image": self.image,
                "prepared": self.prepared,
                "cancellation": self.cancellation,
            }

    def progress(self):
        if self.kind == "training" and self.artifacts:
            serial = self.artifacts / "training-result.log"
            if serial.is_file():
                with serial.open("rb") as stream:
                    stream.seek(max(0, serial.stat().st_size - 16384))
                    matches = re.findall(rb"^ROBOT_LORA_EPOCH epoch=(\d+) steps=(\d+) last_loss=([.\d]+)$",
                                         stream.read().replace(b"\r", b""), re.M)
                if matches:
                    epoch, step, loss = matches[-1]
                    return {"epoch": int(epoch), "steps": int(step), "loss": float(loss)}
        return None

    def result_path(self):
        if self.finished and self.artifacts:
            result = self.artifacts / "result.json"
            if result.is_file() and not result.is_symlink() and result.stat().st_size < 1024 * 1024:
                return result
        return None


class Workspace:
    def __init__(self):
        self.token = secrets.token_urlsafe(32)
        self.job = None
        self.lock = threading.Lock()
        self.preferences = RUNS / "studio-view.json"

    def panel(self):
        try:
            return json.loads(self.preferences.read_text()).get("panel", "setup")
        except (OSError, ValueError, AttributeError):
            return "setup"

    def remember_panel(self, panel):
        if panel not in ("setup", "workspace", "tools"):
            raise ValueError("Unknown Studio panel")
        with self.lock:
            RUNS.mkdir(exist_ok=True, mode=0o700)
            temporary = RUNS / f".studio-view-{secrets.token_hex(8)}"
            temporary.write_text(json.dumps({"panel": panel}))
            temporary.replace(self.preferences)

    def start(self, data):
        with self.lock:
            if self.job and self.job.status() in ("running", "cancelling"):
                raise ValueError("Wait for the current job to finish")
            report = preflight(data, recheck=True)
            if not report["ready"]:
                raise PreflightBlocked(report)
            identifier = datetime.now(timezone.utc).strftime("studio-%Y%m%dT%H%M%S%fZ")
            workdir = RUNS / identifier
            workdir.mkdir(parents=True, mode=0o700)
            try:
                kind, command = launch_spec(data, workdir)
                self.job = Job(workdir, kind, command)
            except OSError as error:
                raise ValueError(str(error)) from error
            return self.job.view()

    def view(self):
        with self.lock:
            job = self.job.view() if self.job else None
            sessions = []
            seen = set()
            for path in sorted(RUNS.glob("studio-*/state-path.txt"), reverse=True):
                if not JOB_ID.fullmatch(path.parent.name):
                    continue
                state = path.read_text().strip()
                if state and state not in seen:
                    seen.add(state)
                    sessions.append({"id": path.parent.name, "state": state})
                    if len(sessions) == 25:
                        break
            return {"job": job, "sessions": sessions}


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, workspace):
        super().__init__(("127.0.0.1", port), Handler)
        self.workspace = workspace
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, format, *args):
        pass

    def respond(self, status, content, media_type):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(content)

    def json(self, status, data):
        self.respond(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.json(403, {"error": "Use the printed loopback address"})
        workspace = self.server.workspace
        if self.path in FILES:
            path, media_type = FILES[self.path]
            return self.respond(200, path.read_bytes(), media_type)
        if self.path == "/api/status":
            return self.json(200, workspace.view())
        if self.path == "/api/setup":
            return self.json(200, {"token": workspace.token, "diagnostics": diagnostics(), "panel": workspace.panel()})
        if self.path.startswith("/api/report/"):
            with workspace.lock:
                job = workspace.job
                if job and self.path == f"/api/report/{job.workdir.name}":
                    result = job.result_path()
                    if result:
                        return self.respond(200, result.read_bytes(), "application/json")
        return self.json(404, {"error": "Unknown route"})

    def do_POST(self):
        workspace = self.server.workspace
        if (self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != self.server.origin
                or not secrets.compare_digest(self.headers.get("X-Studio-Token", ""), workspace.token)):
            return self.json(403, {"error": "Open Studio using the printed local address"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 32768 or self.headers.get_content_type() != "application/json":
                raise ValueError("Use a bounded JSON request")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object")
            if self.path == "/api/jobs":
                return self.json(201, workspace.start(data))
            if self.path == "/api/preflight":
                return self.json(200, preflight(data))
            if self.path == "/api/jobs/cancel":
                with workspace.lock:
                    job = workspace.job
                    if not job or data.get("id") != job.workdir.name:
                        return self.json(404, {"error": "This job is no longer active"})
                    job.cancel()
                    return self.json(202, job.view())
            if self.path == "/api/panel":
                workspace.remember_panel(data.get("panel"))
                return self.json(200, {"saved": True})
            if self.path == "/api/console":
                with workspace.lock:
                    job = workspace.job
                    if not job or data.get("id") != job.workdir.name:
                        raise ValueError("This is no longer the active Robot X session")
                    job.send(data.get("operation"), data.get("value"))
                return self.json(202, {"accepted": True})
            return self.json(404, {"error": "Unknown route"})
        except PreflightBlocked as error:
            return self.json(409, {"error": error.report["problems"][0]["message"], "preflight": error.report})
        except (ValueError, OSError) as error:
            return self.json(400, {"error": str(error)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0, help="Loopback port (default: select a free port)")
    parser.add_argument("--open", action="store_true", help="Open the GUI in the default browser")
    parser.add_argument("--doctor", action="store_true", help="Print host prerequisites and available resources")
    parser.add_argument("--fetch-ubuntu", choices=tuple(UBUNTU_IMAGES), help=argparse.SUPPRESS)
    parser.add_argument("--workdir", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.fetch_ubuntu:
        if (not args.workdir or args.workdir.parent != RUNS or not JOB_ID.fullmatch(args.workdir.name)
                or not args.workdir.is_dir()):
            parser.error("Ubuntu downloads require a Studio run directory")
        try:
            fetch_ubuntu(args.fetch_ubuntu, args.workdir)
        except (OSError, ValueError) as error:
            parser.exit(1, f"{error}\n")
        return
    if args.doctor:
        print(json.dumps(diagnostics(), indent=2))
        return
    workspace = Workspace()
    with Server(args.port, workspace) as server:
        print(f"Viewfinder Studio: {server.origin}", flush=True)
        if args.open:
            threading.Thread(target=webbrowser.open, args=(server.origin,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            if workspace.job and workspace.job.status() in ("running", "cancelling"):
                workspace.job.cancel("studio_shutdown")
                if workspace.job.cancel_worker:
                    workspace.job.cancel_worker.join(timeout=8)


if __name__ == "__main__":
    main()
