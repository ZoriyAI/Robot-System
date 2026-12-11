"""Studio job processes, console output, and cancellation."""

from collections import deque
import codecs
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import threading
import time

from vm_smoke import ROOT

RUNS = ROOT / ".runs"
JOB_ID = re.compile(r"studio-\d{8}T\d{12}Z")
COMMANDS = {
    "status": "status", "task": "task-add", "done": "done",
    "note": "remember", "save": "checkpoint", "timer": "ticks", "isolation": "probe",
}
WRITES = {"task", "done", "note", "save"}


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
                    offset = max(0, serial.stat().st_size - 16384)
                    stream.seek(offset)
                    if offset:
                        stream.readline()
                    data = stream.read().replace(b"\r", b"")
                # Only complete lines are safe while QEMU is appending the log.
                lines = data.rpartition(b"\n")[0].splitlines()
                legacy = None
                for line in reversed(lines):
                    phase = re.fullmatch(
                        rb"ROBOT_LORA_PHASE (prepare_runtime|verify_payload|prepare_data|load_model|"
                        rb"evaluate_before|training|evaluate_after|save_adapter|reload_adapter|verify_adapter)", line)
                    if phase:
                        return {"phase": phase[1].decode("ascii")}
                    step = re.fullmatch(
                        rb"ROBOT_LORA_STEP epoch=(\d{1,9}) steps=(\d{1,9}) total_steps=(\d{1,9}) "
                        rb"last_loss=(-?\d+(?:\.\d+)?|nan|-?inf)", line)
                    if step:
                        epoch, done, total = map(int, step.groups()[:3])
                        if 0 < epoch and 0 < done <= total:
                            loss = float(step[4])
                            return {"phase": "training", "epoch": epoch, "steps": done,
                                    "total_steps": total, "loss": loss if math.isfinite(loss) else None}
                    if legacy is None:
                        old = re.fullmatch(rb"ROBOT_LORA_EPOCH epoch=(\d{1,9}) steps=(\d{1,9}) last_loss=(\d+(?:\.\d+)?)", line)
                        if old and math.isfinite(float(old[3])):
                            legacy = {"epoch": int(old[1]), "steps": int(old[2]), "loss": float(old[3])}
                return legacy
        return None

    def result_path(self):
        if self.finished and self.artifacts:
            result = self.artifacts / "result.json"
            if result.is_file() and not result.is_symlink() and result.stat().st_size < 1024 * 1024:
                return result
        return None
