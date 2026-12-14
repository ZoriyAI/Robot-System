"""Run the local Viewfinder installer and Robot X workspace."""

import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import signal
import sys
from tempfile import mkdtemp
import threading
from urllib.error import HTTPError
from urllib.request import urlopen
import webbrowser

from install import VMWARE_IMAGE, saved_training
from model_server_vm import profile_dir, PROFILE as MODEL_SERVER_PROFILE
from boot_kernel import project_state_path
from robot_agent import RobotClient, filename, installed_skills, publish_skill, queue_skill, read_skill, validate_skill
from robot_tasks import identifier
from training.sft_corpus import MAX_SPLIT_BYTES
from ubuntu_image import MAX_METADATA_BYTES, available_image, checked_image, expected_digest, metadata
from vm_smoke import IMAGE, ROOT
from studio_jobs import COMMANDS, JOB_ID, RUNS, WRITES, Job, read_training_progress
from studio_main import StudioMain
from studio_mcp import StudioMCPNode, free_loopback_port
from service_node.agent_node import agent_action
from service_node.manager import QueueGrants, ServiceNode
from service_node.github_evidence import github_action
from service_node.overview import team_status
from service_node.shared_attempts import read_attempts, task_attempt_metrics
from service_node.schedule import WorkerSchedule
from service_node.team_memory import TeamMemory
from model_server.team_roles import DEFAULT_WORKERS, is_worker_role
from service_node.workflow import approve_plan_task, prepare_plan, read_plan, submit_plan
from studio_preflight import (
    QEMU_RUN, ROBOT_BUILD, UBUNTU_IMAGES, PreflightBlocked, cached_image_integrity, diagnostics,
    image_integrity, input_file, integer, preflight, simulation_accelerator, training_package_options,
)

ASSETS = ROOT / "studio_web"
FILES = {
    "/": (ASSETS / "index.html", "text/html; charset=utf-8"),
    "/studio.css": (ASSETS / "studio.css", "text/css; charset=utf-8"),
    "/studio.js": (ASSETS / "studio.js", "text/javascript; charset=utf-8"),
    "/studio-i18n.js": (ASSETS / "studio-i18n.js", "text/javascript; charset=utf-8"),
    "/studio-skills.js": (ASSETS / "studio-skills.js", "text/javascript; charset=utf-8"),
    "/studio-plan.js": (ASSETS / "studio-plan.js", "text/javascript; charset=utf-8"),
    "/studio-team-memory.js": (ASSETS / "studio-team-memory.js", "text/javascript; charset=utf-8"),
    "/studio-agent-node.js": (ASSETS / "studio-agent-node.js", "text/javascript; charset=utf-8"),
    "/studio-github-evidence.js": (ASSETS / "studio-github-evidence.js", "text/javascript; charset=utf-8"),
    "/studio-team-status.js": (ASSETS / "studio-team-status.js", "text/javascript; charset=utf-8"),
    "/favicon.ico": (ROOT / "presentation" / "favicon.ico", "image/x-icon"),
    "/benchmarks.json": (ROOT / "docs" / "CPU-TRAINING-RESULTS.json", "application/json"),
    "/benchmarks.csv": (ROOT / "docs" / "CPU-LORA.csv", "text/csv; charset=utf-8"),
}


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
                    "robot-grow", "robot-checklist", "training", "training-resume", "training-package",
                    "model-server", "simulation", "ubuntu"):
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
        language = data.get("checklist_language", "en")
        if language not in ("en", "ru"):
            raise ValueError("Choose English or Russian for the startup checklist")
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
        elif language == "ru" and not session and not prepared:
            command += ["--instructions", str(ROOT / "BOOT_CHECKLIST.ru.md")]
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
    elif kind == "model-server":
        command += ["install.py", "model-server", "--run"]
        saved = data.get("resume", "")
        if saved:
            if not isinstance(saved, str) or not MODEL_SERVER_PROFILE.fullmatch(saved):
                raise ValueError("Select a saved Model Server VM.")
            command += ["--resume", str(profile_dir(RUNS / saved))]
        else:
            command += ["--ram-gib", integer(data, "ram", 32, 1024),
                        "--vcpus", integer(data, "cpus", 1, 256),
                        "--disk-gib", integer(data, "disk", 8, 4096)]
            image = input_file(data, "image", ".img")
            if image:
                command += ["--ubuntu-image", image]
    elif kind == "training-package":
        options = training_package_options(data)
        command += ["training/prepare_lora.py", "--output-dir", str(workdir / "training-package")]
        for key, value in options.items():
            command.extend(("--" + key.replace("_", "-"), value))
    elif kind == "training-resume":
        saved, _ = saved_training(data.get("resume"))
        return "training", command + ["install.py", "training-vm", "--resume", str(saved)]
    elif kind == "training":
        hypervisor = data.get("hypervisor")
        run = data.get("run", False)
        if hypervisor not in ("qemu", "vmware") or type(run) is not bool:
            raise ValueError("Choose QEMU or VMware")
        image = input_file(data, "image", ".img")
        payload = input_file(data, "payload", ".iso")
        if run and (not payload or hypervisor != "qemu"):
            raise ValueError("Training execution requires QEMU and a prepared LoRA ISO")
        checkpoint_every = int(integer({"interval": data.get("checkpoint_every", 0)}, "interval", 0, 10_000))
        if checkpoint_every and not run:
            raise ValueError("Enable QEMU LoRA execution to save training checkpoints.")
        command += ["install.py", "training-vm", "--hypervisor", hypervisor,
                    "--ram-gib", integer(data, "ram", 2, 1024),
                    "--vcpus", integer(data, "cpus", 1, 256),
                    "--disk-gib", integer(data, "disk", 4, 4096)]
        if image:
            command += ["--ubuntu-image", image]
        if payload:
            command += ["--lora-payload", payload]
        if checkpoint_every:
            command += ["--checkpoint-every", str(checkpoint_every)]
        if run:
            command += ["--run"]
    else:
        local_model = data.get("model", False)
        integrated = data.get("integrated", False)
        live = data.get("live", False)
        if any(type(option) is not bool for option in (local_model, integrated, live)) or live and (integrated or local_model):
            raise ValueError("Invalid simulation options")
        command += ["vm_smoke.py"]
        if simulation_accelerator(data) == "tcg":
            command.extend(("--accel", "tcg"))
        if live:
            command.append("--interactive")
        if local_model:
            command.append("--ollama")
        if integrated:
            command.append("--integrated")
    return kind, command


def fetch_ubuntu(hypervisor, workdir):
    standard, base = UBUNTU_IMAGES[hypervisor]
    target = available_image(standard, RUNS)
    try:
        digest = checked_image(target)
    except (ValueError, OSError):
        target = workdir / "ubuntu" / standard.name
        target.parent.mkdir(mode=0o700)
        for path in metadata(target):
            download_ubuntu_file(base, path, MAX_METADATA_BYTES)
        expected_digest(target)
        download_ubuntu_file(base, target, 2 * 1024**3)
        digest = checked_image(target)
        target.with_name("verified.sha256").write_text(digest + "\n")
    print(f"Verified signed Ubuntu SHA256: {digest}", flush=True)
    print(f"Verified Ubuntu image: {target}", flush=True)


def download_ubuntu_file(base, path, max_size):
    print(f"Downloading {path.name} from Ubuntu", flush=True)
    with urlopen(base + path.name, timeout=45) as source, path.open("xb") as output:
        length = 0
        while chunk := source.read(1024 * 1024):
            length += len(chunk)
            if length > max_size:
                raise ValueError(f"Unexpected image size reported for {path.name}")
            output.write(chunk)


class Workspace:
    def __init__(self, service_state=None, agent_state=None):
        self.token = secrets.token_urlsafe(32)
        self.job = None
        self.lock = threading.Lock()
        self.preferences = RUNS / "studio-view.json"
        self.skills_dir = RUNS / "studio-skills"
        self.cluster = StudioMain(RUNS / "studio-main")
        self.mcp_node = StudioMCPNode(RUNS / "studio-mcp-node", self.cluster)
        self.service_node = ServiceNode(service_state or RUNS / "studio-service-node")
        self.agent_state = agent_state or RUNS / "studio-agent-node"
        self.worker_schedule = WorkerSchedule(self.service_node)
        self.team_memory = TeamMemory(self.service_node)
        self.service_receipt = None

    def service_action(self, action, data):
        node = self.service_node
        if action == "connection":
            return node.connection(data.get("role"))
        if action == "task":
            return node.create_task(data.get("title"), data.get("description"), data.get("request_id"),
                                    cloud_review=data.get("cloud_review", False))
        if action == "enable-cloud-review":
            return node.enable_cloud_review()
        if action == "enable-cloud-proposals":
            return node.enable_cloud_proposals()
        if action == "cloud-proposals":
            from service_node.cloud_proposals import list_proposals

            return list_proposals(node, data.get("task_id"))
        if action in ("cloud-visibility", "withdraw-cloud-review", "prepare-cloud-submission"):
            return node.cloud_visibility(data.get("task_id"), withdraw=action == "withdraw-cloud-review",
                                         prepare_submission=action == "prepare-cloud-submission")
        if action == "register-worker":
            return node.register_worker(data.get("role"))
        if action == "enable-attempt-sharing":
            return node.enable_attempt_sharing()
        self.service_receipt = None
        if action == "stop":
            return node.stop()
        if action == "start":
            existing = node.config.exists()
            port = node.load()["task_port"] if existing else free_loopback_port()
            node.initialize(port, share_attempts=not existing, network_pool=data.get("network_pool"))
        self.service_receipt = node.start() if action == "start" else node.check()
        return self.service_receipt

    def team_memory_action(self, data):
        action = data.get("action")
        memory = self.team_memory
        if action == "status":
            return memory.status()
        if action == "start":
            return memory.start(free_loopback_port())
        if action == "stop":
            return memory.stop()
        if action == "publish":
            return memory.publish(data.get("title"), data.get("body"))
        if action == "read":
            return memory.read(data.get("reference"))
        raise ValueError("Choose a Team Memory action.")

    def schedule_action(self, data):
        action, role = data.get("action"), data.get("role")
        if action == "configure":
            return self.worker_schedule.update(role, data.get("runner"), data.get("interval"), data.get("timeout", 600))
        if action == "pause":
            return self.worker_schedule.pause(role)
        if action == "resume":
            return self.worker_schedule.activate(role)
        raise ValueError("scheduleAction")

    def team_plan_action(self, data):
        action = data.get("action")
        node = self.service_node
        if action == "preview":
            return prepare_plan(data.get("plan"))
        if action == "submit":
            plan = prepare_plan(data.get("plan"))
            if data.get("sha256") != plan["sha256"]:
                raise ValueError("teamPlanChanged")
            receipt = submit_plan(node, plan)
            return read_plan(node, receipt["id"])
        if action == "read":
            return read_plan(node, data.get("id"))
        if action == "approve":
            result = approve_plan_task(node, data.get("id"), data.get("task_id"), data.get("approval_id"),
                                       data.get("evidence"))
            return read_plan(node, result["id"])
        raise ValueError("teamPlanAction")

    def panel(self):
        try:
            return json.loads(self.preferences.read_text()).get("panel", "setup")
        except (OSError, ValueError, AttributeError):
            return "setup"

    def remember_panel(self, panel):
        if panel not in ("setup", "workspace", "tools", "skills"):
            raise ValueError("Unknown Studio panel")
        with self.lock:
            RUNS.mkdir(exist_ok=True, mode=0o700)
            temporary = RUNS / f".studio-view-{secrets.token_hex(8)}"
            temporary.write_text(json.dumps({"panel": panel}))
            temporary.replace(self.preferences)

    def skills(self):
        return installed_skills(ROOT / "skills") + installed_skills(self.skills_dir)

    def publish(self, draft):
        skill = validate_skill(draft)
        name = filename(skill["name"], skill["version"])
        if (ROOT / "skills" / name).exists():
            raise FileExistsError("skill_version_exists")
        publish_skill(skill, self.skills_dir)
        return skill

    def simulator(self, job_id=None):
        with self.lock:
            job = self.job
            if (not job or not job.simulation_ready or job.status() != "running"
                    or job_id is not None and job_id != job.workdir.name):
                raise ValueError("simulator_not_ready")
            folder = job.artifacts
            return RobotClient((folder / "api-url").read_text().strip(), folder / "api-token")

    def run_skill(self, data):
        name = filename(data.get("name"), data.get("version"))
        bundled = ROOT / "skills" / name
        skill = read_skill(bundled if bundled.is_file() else self.skills_dir / name)
        client = self.simulator(data.get("job_id", ""))
        result = queue_skill(client, skill, data.get("request_id"))
        return {key: value for key, value in result.items() if key != "snapshot_id"}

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
            servers = []
            for path in sorted(RUNS.glob("model-server-*/profile.json"), reverse=True)[:25]:
                if not MODEL_SERVER_PROFILE.fullmatch(path.parent.name):
                    continue
                try:
                    info = json.loads(path.read_text())
                    if info["profile"] == "model-server":
                        servers.append({"id": path.parent.name, "ram": info["ram_gib"], "cpus": info["vcpus"]})
                except (OSError, ValueError, KeyError, TypeError):
                    continue
            training = []
            for path in sorted(RUNS.glob("training-*/profile.json"), reverse=True)[:30]:
                try:
                    run, info = saved_training(path.parent.name)
                    for trace in sorted(run.glob("attempt-*/training-result.log"), reverse=True):
                        progress = read_training_progress(trace) or {}
                        if step := progress.get("checkpoint_step"):
                            training.append({"id": run.name, "ram": info["ram_gib"], "cpus": info["vcpus"], "step": step})
                            break
                except (ValueError, OSError, TypeError, KeyError):
                    continue
            return {"job": job, "sessions": sessions, "model_servers": servers, "training_sessions": training}


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, workspace):
        super().__init__(("127.0.0.1", port), Handler)
        self.workspace = workspace
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"


def latest_training_package():
    for manifest in sorted(RUNS.glob("studio-*/training-package/result.json"), reverse=True)[:25]:
        if not JOB_ID.fullmatch(manifest.parent.parent.name) or manifest.is_symlink():
            continue
        try:
            if manifest.stat().st_size > 4096:
                continue
            data = json.loads(manifest.read_text(encoding="utf-8"))
            payload = manifest.parent / "lora-cpu.iso"
            if (data["schema_version"] == 1 and data["iso"] == payload.name and
                    re.fullmatch(r"[a-f0-9]{64}", data["sha256"]) and
                    payload.is_file() and not payload.is_symlink() and payload.resolve().is_relative_to(RUNS.resolve())):
                return str(payload)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def store_training_split(stream, length, root):
    if type(length) is not int or not 1 <= length <= MAX_SPLIT_BYTES:
        raise ValueError("training_file_size")
    if root.is_symlink():
        raise OSError("Local training directory is a link")
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    folder = Path(mkdtemp(prefix="examples-", dir=root))
    partial = folder / "upload.part"
    with partial.open("xb") as output:
        remaining = length
        while remaining:
            chunk = stream.read(min(remaining, 64 * 1024))
            if not chunk:
                raise ValueError("training_file_incomplete")
            output.write(chunk)
            remaining -= len(chunk)
    result = folder / "examples.jsonl"
    partial.rename(result)
    return result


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
        try:
            self.end_headers()
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError):
            # Refreshing or closing a tab can cancel in-flight status checks.
            return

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
            report = workspace.view()
            if secrets.compare_digest(self.headers.get("X-Studio-Token", ""), workspace.token):
                report["training_package"] = latest_training_package()
            return self.json(200, report)
        if self.path == "/api/setup":
            return self.json(200, {"token": workspace.token, "diagnostics": diagnostics(), "panel": workspace.panel()})
        if self.path in ("/api/skills", "/api/tasks", "/api/mcp-node/status", "/api/service-node/status",
                         "/api/service-node/results", "/api/service-node/schedules"):
            if not secrets.compare_digest(self.headers.get("X-Studio-Token", ""), workspace.token):
                return self.json(403, {"error": "Open Studio using the printed local address"})
            try:
                if self.path == "/api/service-node/schedules":
                    node = workspace.service_node
                    workers = node.worker_roster(node.load())[0] if node.config.is_file() else DEFAULT_WORKERS
                    return self.json(200, {"schedules": [workspace.worker_schedule.status(role) for role in workers]})
                if self.path == "/api/service-node/results":
                    return self.json(200, {"attempts": workspace.service_node.recent_attempts()})
                if self.path == "/api/service-node/status":
                    node = workspace.service_node
                    configured = node.config.is_file()
                    config = node.load() if configured else {}
                    grants = node.queue_grants(config) if configured else QueueGrants()
                    names = {role for path in workspace.agent_state.glob("worker-*.agent.json") if not path.is_symlink()
                             and is_worker_role(role := path.name.removesuffix(".agent.json"))}
                    return self.json(200, {"configured": configured, "node": workspace.service_receipt,
                                           "network_pool": config.get("network_pool"),
                                           "attempt_sharing": grants.sharing, "workers": list(grants.workers), "agent_workers": sorted(names),
                                           "cloud_review": grants.cloud_review, "cloud_proposals": grants.cloud_proposals})
                if self.path == "/api/mcp-node/status":
                    return self.json(200, workspace.mcp_node.status())
                if self.path == "/api/skills":
                    return self.json(200, {"skills": workspace.skills()})
                return self.json(200, workspace.simulator().request("/v1/tasks"))
            except (ValueError, OSError) as error:
                return self.json(400, {"error": str(error)})
        if self.path.startswith("/api/report/"):
            with workspace.lock:
                job = workspace.job
                if job and self.path == f"/api/report/{job.workdir.name}":
                    result = job.result_path()
                    if result:
                        return self.respond(200, result.read_bytes(), "application/json")
        if self.path.startswith("/api/startup/"):
            with workspace.lock:
                job = workspace.job
                if job and self.path == f"/api/startup/{job.workdir.name}":
                    startup = job.simulation_startup()
                    if startup:
                        return self.json(200, startup)
        return self.json(404, {"error": "Unknown route"})

    def local_write(self):
        return (self.headers.get("Host") == self.server.host
                and self.headers.get("Origin") == self.server.origin
                and secrets.compare_digest(self.headers.get("X-Studio-Token", ""), self.server.workspace.token))

    def do_PUT(self):
        if not self.local_write():
            return self.json(403, {"error": "Open Studio using the printed local address"})
        if self.path != "/api/training-inputs":
            return self.json(404, {"error": "Unknown route"})
        length = self.headers.get("Content-Length", "")
        if (self.headers.get_content_type() != "application/octet-stream"
                or self.headers.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,8}", length)):
            return self.json(400, {"error": "training_file_size"})
        try:
            path = store_training_split(self.rfile, int(length), RUNS / "training-inputs")
        except ValueError as error:
            return self.json(400, {"error": str(error)})
        except OSError:
            return self.json(409, {"error": "training_file_unavailable"})
        return self.json(201, {"path": str(path)})

    def do_POST(self):
        workspace = self.server.workspace
        if not self.local_write():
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
            if self.path == "/api/cluster/open":
                return self.json(200, workspace.cluster.open())
            if self.path == "/api/mcp-node/start":
                return self.json(200, workspace.mcp_node.start())
            if self.path == "/api/mcp-node/connection":
                return self.json(200, workspace.mcp_node.connection())
            if self.path == "/api/mcp-node/stop":
                return self.json(200, workspace.mcp_node.stop())
            if self.path in ("/api/service-node/start", "/api/service-node/check", "/api/service-node/stop",
                             "/api/service-node/connection", "/api/service-node/task", "/api/service-node/enable-attempt-sharing",
                             "/api/service-node/register-worker", "/api/service-node/enable-cloud-review",
                             "/api/service-node/cloud-visibility", "/api/service-node/withdraw-cloud-review",
                             "/api/service-node/enable-cloud-proposals", "/api/service-node/cloud-proposals",
                             "/api/service-node/prepare-cloud-submission"):
                return self.json(200, workspace.service_action(self.path.rsplit("/", 1)[1], data))
            if self.path == "/api/service-node/schedules":
                return self.json(200, workspace.schedule_action(data))
            if self.path == "/api/agent-node":
                return self.json(200, agent_action(workspace.agent_state, data))
            if self.path == "/api/service-node/github-evidence":
                return self.json(200, github_action(workspace.service_node, data))
            if self.path == "/api/service-node/team-status":
                return self.json(200, team_status(workspace.service_node, data.get("task_id")))
            if self.path == "/api/service-node/team-attempts":
                return self.json(200, read_attempts(workspace.service_node, data.get("task_id"), data.get("receipt_id")))
            if self.path == "/api/service-node/team-attempt-metrics":
                return self.json(200, task_attempt_metrics(workspace.service_node, data.get("task_id"), data.get("receipt_id")))
            if self.path == "/api/service-node/team-plan":
                return self.json(200, workspace.team_plan_action(data))
            if self.path == "/api/service-node/team-memory":
                return self.json(200, workspace.team_memory_action(data))
            if self.path == "/api/skills/check":
                return self.json(200, {"skill": validate_skill(data.get("skill"))})
            if self.path == "/api/skills/publish":
                return self.json(201, {"skill": workspace.publish(data.get("skill"))})
            if self.path == "/api/skills/run":
                return self.json(202, workspace.run_skill(data))
            if self.path == "/api/tasks/retry":
                task = identifier(data.get("task_id"))
                client = workspace.simulator(data.get("job_id", ""))
                return self.json(202, client.request(f"/v1/tasks/{task}/retry", method="POST"))
            if self.path == "/api/model-server/link":
                with workspace.lock:
                    job = workspace.job
                    if (not job or job.workdir.name != data.get("id") or job.kind != "model-server"
                            or job.status() != "running" or not job.dashboard or not job.artifacts):
                        return self.json(404, {"error": "Запустите виртуальную машину сервера моделей."})
                    key_path = profile_dir(job.artifacts) / "admin.key"
                    if not key_path.is_file() or key_path.is_symlink():
                        raise ValueError("Ключ панели моделей отсутствует.")
                    key = key_path.read_text().strip()
                    if not re.fullmatch(r"[A-Za-z0-9_-]{32,72}", key):
                        raise ValueError("Некорректный ключ панели моделей.")
                    return self.json(200, {"url": f"{job.dashboard}/#access={key}"})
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
                    attempt = job.send(data.get("operation"), data.get("value"))
                return self.json(202, {"accepted": True, "attempt": attempt})
            return self.json(404, {"error": "Unknown route"})
        except PreflightBlocked as error:
            return self.json(409, {"error": error.report["problems"][0]["message"], "preflight": error.report})
        except FileExistsError:
            return self.json(409, {"error": "skill_version_exists"})
        except HTTPError as error:
            with error:
                return self.json(error.code, json.load(error))
        except (ValueError, OSError) as error:
            return self.json(400, {"error": str(error)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=0, help="Loopback port (default: select a free port)")
    parser.add_argument("--open", action="store_true", help="Open the GUI in the default browser")
    parser.add_argument("--service-state", type=Path, help="Open an existing private Service Node workspace")
    parser.add_argument("--agent-state", type=Path, help="Open an existing private Agent Node workspace")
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
    workspace = Workspace(service_state=args.service_state, agent_state=args.agent_state)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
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
                    workspace.job.cancel_worker.join()
        finally:
            workspace.mcp_node.stop()
            workspace.cluster.shutdown()


if __name__ == "__main__":
    main()
