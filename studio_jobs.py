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

from vm_smoke import ROOT, SIMULATION_OUTCOMES, SIMULATION_PHASES, STARTUP_MARKERS, startup_serial_markers

RUNS = ROOT / ".runs"
JOB_ID = re.compile(r"studio-\d{8}T\d{12}Z")
COMMANDS = {
    "status": "status", "task": "task-add", "done": "done",
    "note": "remember", "save": "checkpoint", "timer": "ticks", "isolation": "probe",
}
WRITES = {"task", "done", "note", "save"}
TRAINING_PHASE = re.compile(rb"^ROBOT_LORA_STAGE (preparation|baseline|optimizing|evaluation|reload|complete)$", re.M)
TRAINING_PROGRESS = re.compile(rb"^ROBOT_LORA_PROGRESS steps=(\d{1,7}) total=(\d{1,7}) tokens=(\d{1,12}) elapsed_ms=(\d{1,12})$", re.M)


TRAINING_RESUME = re.compile(rb"^ROBOT_LORA_RESUME step=\d+$", re.M)


def optimizer_estimate(samples):
    # Drop the first interval of the attempt, including the first step after resume.
    intervals = []
    previous = None
    for current in samples:
        steps, total, _, elapsed = current
        if previous:
            old_steps, old_total, _, old_elapsed = previous
            if steps == old_steps and total == old_total:
                continue
            if total != old_total or steps < old_steps or elapsed <= old_elapsed:
                intervals.clear()
            else:
                interval_ms = elapsed - old_elapsed
                intervals.append((interval_ms / (steps - old_steps), interval_ms))
        previous = current
    if not previous or len(intervals) < 3 or previous[0] >= previous[1]:
        return None
    recent = intervals[1:][-5:]
    remaining = previous[1] - previous[0]
    rates = [duration for duration, _ in recent]
    return {
        "earliest_seconds": max(1, math.floor(min(rates) * remaining / 1000)),
        "latest_seconds": max(1, math.ceil(max(rates) * remaining / 1000)),
        "sample_count": len(recent),
        "refresh_seconds": max(20, math.ceil(3 * max(period for _, period in recent) / 1000)),
    }


def read_training_progress(serial):
    if not serial.is_file():
        return None
    with serial.open("rb") as stream:
        stream.seek(max(0, serial.stat().st_size - 16384))
        rows = stream.read().replace(b"\r", b"").rpartition(b"\n")[0]
    result = {}
    samples = re.findall(rb"^ROBOT_LORA_EPOCH epoch=(\d+) steps=(\d+) last_loss=([.\d]+)$", rows, re.M)
    if samples:
        epoch, steps, loss = samples[-1]
        result.update(epoch=int(epoch), steps=int(steps), loss=float(loss))
    checkpoints = re.findall(rb"^ROBOT_LORA_(?:CHECKPOINT|RESUME) step=(\d+)$", rows, re.M)
    if checkpoints:
        result["checkpoint_step"] = int(checkpoints[-1])
    phases = list(TRAINING_PHASE.finditer(rows))
    if phases:
        result["phase"] = phases[-1][1].decode("ascii")
    samples = []
    for sample in TRAINING_PROGRESS.finditer(rows):
        steps, total, tokens, elapsed = values = tuple(map(int, sample.groups()))
        if 0 < total and steps <= total:
            samples.append((sample.start(), values))
    if samples:
        steps, total, tokens, elapsed = samples[-1][1]
        result.update(optimizer_steps=steps, total_steps=total, input_tokens=tokens, optimizer_elapsed_ms=elapsed)
        if not phases and steps < total:
            # Optimizer records can outlive the stage marker in the bounded tail.
            result["phase"] = "optimizing"
    if result.get("phase") == "optimizing":
        boundary = max((record.end() for record in TRAINING_RESUME.finditer(rows)), default=0)
        if phases:
            boundary = max(boundary, phases[-1].end())
        estimate = optimizer_estimate(values for start, values in samples if start > boundary)
        if estimate:
            result["optimizer_estimate"] = estimate
    return result or None


class Job:
    SHUTDOWN_SIGNALS = ((signal.SIGINT, 0.8), (signal.SIGTERM, 0.8), (signal.SIGKILL, 1.2))
    GUEST_GRACE_SECONDS = 2
    UBUNTU_GRACE_SECONDS = 20

    def __init__(self, workdir, kind, command):
        self.workdir = workdir
        self.kind = kind
        self.output = deque()
        self.output_chars = 0
        self.lock = threading.RLock()
        self.artifacts = None
        self.image = None
        self.prepared = None
        self.dashboard = None
        self.interactive_simulation = kind == "simulation" and "--interactive" in command
        self.simulation_ready = False
        self.ready = False
        self.busy = False
        self.refresh = True
        self.collecting = None
        self.snapshot = []
        self.feedback = ""
        self.console_attempt = 0
        self.optimizer_sample = None
        self.optimizer_observed = None
        self.exit_requested = False
        self.guest_exited = False
        self.finished = False
        self.exit_code = None
        self.cancellation = None
        self.cancel_worker = None
        self.process = subprocess.Popen(
            command, cwd=ROOT,
            stdin=subprocess.PIPE if kind == "robot-workspace" or self.interactive_simulation else subprocess.DEVNULL,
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
        if prefix in ("Kernel artifacts", "VM artifacts", "Run artifacts", "ISO artifacts",
                      "Training attempt artifacts", "Training package artifacts") and path:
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
        if (self.kind == "model-server" and prefix == "Model Server address"
                and re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", path)):
            self.dashboard = path
        if prefix == "API ready" and self.interactive_simulation and self.artifacts:
            self.simulation_ready = True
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
              or line in ("already done", "unknown task", "text required", "save uncertain; restart to check disk")):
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
            console = self.kind == "robot-workspace" and self.ready and not self.busy and not self.exit_requested
            simulator = self.interactive_simulation and self.simulation_ready
            graceful = console or simulator
            self.cancellation = {"reason": reason, "guest_exit_requested": graceful,
                                 "signals": [], "complete": False, "group_stopped": False}
            if graceful:
                self.exit_requested = True
                try:
                    if simulator:
                        self.process.stdin.write(b"stop\n")
                        self.process.stdin.flush()
                    else:
                        self.write("exit")
                except OSError:
                    graceful = False
            self.cancel_worker = threading.Thread(target=self.cancel_group, args=(graceful,), daemon=True)
            self.cancel_worker.start()

    def cancel_group(self, graceful):
        if graceful:
            self.wait_group(self.UBUNTU_GRACE_SECONDS if self.interactive_simulation else self.GUEST_GRACE_SECONDS)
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
            self.feedback = ""
            self.console_attempt += 1
            return self.console_attempt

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
                "console_attempt": self.console_attempt,
                "exit_code": self.exit_code, "output": "".join(self.output)[-48000:],
                "artifacts": str(self.artifacts or self.workdir),
                "log": str(self.workdir / "job.log"),
                "result": self.result_path() is not None, "progress": self.progress(), "image": self.image,
                "prepared": self.prepared,
                "dashboard": self.dashboard if self.status() == "running" else None,
                "interactive_simulation": self.interactive_simulation,
                "simulation_ready": self.simulation_ready and self.status() == "running",
                "simulation_startup": self.simulation_startup(),
                "cancellation": self.cancellation,
            }

    def progress(self):
        if self.kind != "training" or not self.artifacts:
            return None
        progress = read_training_progress(self.artifacts / "training-result.log")
        if self.status() != "running" or not progress or not (estimate := progress.get("optimizer_estimate")):
            return progress
        now = time.monotonic()
        sample = (progress["optimizer_steps"], progress["optimizer_elapsed_ms"])
        if sample != self.optimizer_sample:
            self.optimizer_sample = sample
            self.optimizer_observed = now
        if now - self.optimizer_observed > estimate["refresh_seconds"]:
            del progress["optimizer_estimate"]
            progress["optimizer_estimate_stale"] = True
        return progress

    def simulation_startup(self):
        if self.kind != "simulation" or not self.artifacts:
            return None
        path = self.artifacts / "startup.json"
        try:
            if path.is_symlink() or path.stat().st_size > 8192:
                return None
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if (not isinstance(data, dict) or data.get("schema_version") != 1
                or data.get("accelerator") not in ("kvm", "tcg")
                or data.get("stage") not in ("control_socket_pending", "guest_ready_pending", "ready")):
            return None
        failure = data.get("failure")
        if failure not in ("interrupted", "timeout", "qemu_exited", "protocol_or_io_error"):
            failure = None
        markers = data.get("serial_tail_markers") or ()
        if not isinstance(markers, (tuple, list)):
            markers = ()
        if data["stage"] == "guest_ready_pending" and not failure:
            markers = startup_serial_markers(self.artifacts / "guest-console.log") or markers
        result = {"schema_version": 1, "accelerator": data["accelerator"], "stage": data["stage"],
                  "serial_tail_markers": [label for label, _ in STARTUP_MARKERS if label in markers],
                  "failure": failure}
        for key, values in (("verification_phase", SIMULATION_PHASES), ("outcome", SIMULATION_OUTCOMES)):
            result[key] = data[key] if data.get(key) in values else None
        for key in ("readiness_timeout_seconds", "socket_seconds", "ready_seconds", "run_elapsed_seconds", "qemu_exit_code"):
            value = data.get(key)
            result[key] = value if type(value) in (int, float) and abs(value) < 10**7 else None
        image = data.get("ubuntu_image_sha256")
        result["ubuntu_image_sha256"] = image if isinstance(image, str) and re.fullmatch(r"[0-9a-f]{64}", image) else None
        return result

    def result_path(self):
        if self.finished and self.artifacts:
            result = self.artifacts / "result.json"
            if result.is_file() and not result.is_symlink() and result.stat().st_size < 1024 * 1024:
                return result
        return None
