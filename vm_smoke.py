"""Boot and exercise an isolated Ubuntu guest using the installed QEMU."""

import argparse
from base64 import b64encode
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
from secrets import token_hex
import socket
import subprocess
import sys
from threading import Thread
import time
from uuid import uuid4
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from qemu_firmware import require_firmware
from robot_api import action_path
from ubuntu_image import available_image, checked_image
from vm_transport import connect_local_socket


ROOT = Path(__file__).resolve().parent
IMAGE = "ubuntu-24.04-minimal-cloudimg-amd64.img"
MODEL = "huihui_ai/qwen3.5-abliterated:9b"
OLLAMA = "http://127.0.0.1:18088/api/chat"


def prepare_guest(run, image, api_token):
    guest = run / "guest.qcow2"
    subprocess.run(
        ["qemu-img", "create", "-f", "qcow2", "-F", "qcow2", "-b", str(image), str(guest)],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    (run / "meta-data").write_text(f"instance-id: {run.name}\nlocal-hostname: robot-lab\n")
    (run / "network-config").write_text(
        'version: 2\nethernets:\n  robot-nat:\n    match:\n'
        '      macaddress: "52:54:00:11:22:33"\n    dhcp4: true\n    dhcp6: false\n'
    )
    runtime = b64encode((ROOT / "robot_runtime.py").read_bytes()).decode()
    api = b64encode((ROOT / "robot_api.py").read_bytes()).decode()
    tasks = b64encode((ROOT / "robot_tasks.py").read_bytes()).decode()
    api_secret = b64encode(api_token.encode()).decode()
    (run / "user-data").write_text(f"""#cloud-config
package_update: false
package_upgrade: false
ssh_pwauth: false
write_files:
  - path: /opt/robot/robot_runtime.py
    permissions: '0644'
    encoding: b64
    content: {runtime}
  - path: /opt/robot/robot_api.py
    permissions: '0644'
    encoding: b64
    content: {api}
  - path: /opt/robot/robot_tasks.py
    permissions: '0644'
    encoding: b64
    content: {tasks}
  - path: /run/robot-api-token
    permissions: '0600'
    encoding: b64
    content: {api_secret}
runcmd:
  - [udevadm, settle, "--timeout=20"]
  - [python3, /opt/robot/robot_runtime.py, --port, /dev/virtio-ports/org.robot.control, --api-token-file, /run/robot-api-token, --task-db, /var/lib/robot-control/tasks.sqlite3]
power_state:
  delay: now
  mode: poweroff
  timeout: 60
  condition: true
""")
    subprocess.run(
        ["xorriso", "-as", "mkisofs", "-quiet", "-output", "seed.iso",
         "-volid", "cidata", "-rock", "-joliet", "user-data", "meta-data", "network-config"],
        cwd=run, check=True,
    )


def guest_command(api_port, accel, firmware_drives):
    return [
        "nice", "-n", "10", "qemu-system-x86_64",
        "-machine", f"q35,accel={accel}", "-cpu", "host" if accel == "kvm" else "max",
        "-smp", "1", "-m", "1024",
        "-display", "none", "-monitor", "none", "-serial", "file:guest-console.log",
        *firmware_drives,
        "-drive", "file=guest.qcow2,if=virtio,format=qcow2",
        "-drive", "file=seed.iso,if=virtio,format=raw,readonly=on",
        "-nic", f"user,model=virtio-net-pci,mac=52:54:00:11:22:33,hostfwd=tcp:127.0.0.1:{api_port}-:8080",
        "-device", "virtio-serial-pci",
        "-chardev", "socket,id=robot,path=robot.sock,server=on,wait=off",
        "-device", "virtserialport,chardev=robot,name=org.robot.control",
    ]


def connect_guest(run, process, ready_timeout=120):
    sock = socket.socket(socket.AF_UNIX)
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError(f"QEMU exited early with status {process.returncode}")
            try:
                connect_local_socket(sock, run / "robot.sock")
                sock.settimeout(ready_timeout)
                return sock
            except (ConnectionRefusedError, FileNotFoundError):
                time.sleep(0.1)
        raise TimeoutError("QEMU control socket did not become available")
    except BaseException:
        sock.close()
        raise


# Only fixed labels from the bounded serial tail may enter a public receipt.
# Guest output can contain credentials, paths, and arbitrary user-controlled text.
STARTUP_MARKERS = (
    ("kernel", b"Linux version "),
    ("cloud_init_local", b"running 'init-local'"),
    ("cloud_init_network", b"running 'init'"),
    ("cloud_init_config", b"running 'modules:config'"),
    ("cloud_init_final", b"running 'modules:final'"),
    ("cloud_init_finished", b" finished at "),
)
STARTUP_TAIL_BYTES = 256 * 1024
SIMULATION_PHASES = ("prepare_guest", "launch_qemu", "control_socket", "wait_for_guest", "guest_checks",
                     "guest_shutdown", "integrated_workflow", "check_contract", "live_session")
SIMULATION_OUTCOMES = ("pending", "serving", "passed", "failed", "interrupted")


def startup_serial_markers(path):
    try:
        with path.open("rb") as stream:
            stream.seek(0, os.SEEK_END)
            stream.seek(max(0, stream.tell() - STARTUP_TAIL_BYTES))
            tail = stream.read(STARTUP_TAIL_BYTES)
    except OSError:
        return None
    # Do not mistake arbitrary "finished at" messages for cloud-init.
    lines = tail.splitlines()
    return [
        label for label, marker in STARTUP_MARKERS
        if any(marker in line and (label == "kernel" or b"Cloud-init v." in line)
               for line in lines)
    ]


def write_startup_receipt(run, startup, process, started):
    receipt = {
        **startup,
        "run_elapsed_seconds": round(time.monotonic() - started, 3),
        "qemu_exit_code": process.poll() if process is not None else None,
        "serial_tail_markers": startup_serial_markers(run / "guest-console.log"),
    }
    target = run / "startup.json"
    pending = run / ".startup.json.tmp"
    pending.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    pending.replace(target)


def require(condition, name):
    if not condition:
        raise RuntimeError(f"guest check failed: {name}")


def camera_prompt_registry(snapshot):
    return {"devices": [
        {"id": device["id"], "kind": device["kind"], "generation": device["generation"],
         "capabilities": [
             {key: capability[key] for key in ("operation", "arguments")}
             for capability in device["capabilities"] if capability["operation"] == "camera.set_mode"
         ]}
        for device in snapshot["devices"] if device["kind"] == "camera"
    ]}


def choose_action(snapshot):
    schema = {
        "type": "object",
        "properties": {
            "device_id": {"type": "string"},
            "generation": {"type": "integer"},
            "operation": {"type": "string"},
            "arguments": {"type": "object"},
        },
        "required": ["device_id", "generation", "operation", "arguments"],
        "additionalProperties": False,
    }
    body = {
        "model": MODEL,
        "stream": False,
        "think": False,
        "keep_alive": -1,
        "format": schema,
        "options": {"temperature": 0, "num_predict": 256},
        "messages": [
            {"role": "system", "content": "Верни одну операцию в JSON по реестру устройств. "
             "Копируй id устройства в device_id и его generation. "
             "Указывай точное operation и только необходимые arguments."},
            {"role": "user", "content": "Робот должен остаться на месте. Выставь переднюю "
             "камеру на 640x480. Реестр: "
             + json.dumps(camera_prompt_registry(snapshot), ensure_ascii=False, separators=(",", ":"))},
        ],
    }
    req = Request(OLLAMA, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(req, timeout=35) as response:
        data = json.load(response)
    metrics = {name: data[name] for name in ("prompt_eval_count", "prompt_eval_cached_count",
                                              "prompt_eval_duration", "eval_count", "eval_duration",
                                              "total_duration") if name in data}
    return data["model"], json.loads(data["message"]["content"]), metrics


class GuestApi:
    def __init__(self, run, port, token):
        self.run = run
        self.base_url = f"http://127.0.0.1:{port}"
        self.token = token
        self.opener = build_opener(ProxyHandler({}))

    def request(self, path, body=None, authorized=True, *, method=None):
        headers = {"Authorization": "Bearer " + self.token} if authorized else {}
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body, allow_nan=False).encode()
        else:
            data = None
        req = Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            response = self.opener.open(req, timeout=10)
        except HTTPError as error:
            response = error
        with response:
            status, returned = response.status, json.load(response)
        with (self.run / "api-exchange.jsonl").open("a") as history:
            record = {"path": path, "body": body, "authorized": authorized, "status": status, "response": returned}
            history.write(json.dumps(record) + "\n")
        return status, returned

    def get(self, path):
        status, data = self.request(path)
        require(status == 200, f"API GET {path}: {status}")
        return data

    def invoke(self, command):
        args = {
            "generation": command["generation"], "arguments": command["arguments"],
        }
        if command["operation"] != "drive.emergency_stop":
            args["snapshot_id"] = command["snapshot_id"]
        return self.request(action_path(command["device_id"], command["operation"]), args)


def exercise_guest(run, sock, use_ollama, api, leave_running, integrated=False, interactive=False, on_ready=None):
    stream = sock.makefile("rb")
    report = {}
    with stream:
        def receive():
            line = stream.readline(16_385)
            if not line or len(line) > 16_384 or not line.endswith(b"\n"):
                raise RuntimeError("Missing or incomplete response from guest")
            return json.loads(line)

        def request(op, **fields):
            sock.sendall(json.dumps({"op": op, **fields}, allow_nan=False).encode() + b"\n")
            answer = receive()
            with (run / "exchange.jsonl").open("a") as history:
                history.write(json.dumps({"operation": op, "request": fields, "guest": answer}) + "\n")
            return answer

        def expect_ok(op, **fields):
            response = request(op, **fields)
            require(response.get("ok") is True, f"{op}: {response}")
            return response["result"]

        try:
            report["guest"] = receive()
        except TimeoutError as failure:
            raise RuntimeError(f"Ubuntu guest did not report readiness; see {run / 'guest-console.log'}") from failure
        require(report["guest"].get("event") == "ready", "guest ready")
        require(report["guest"]["boot_id"] != Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                "separate kernel boot id")
        require("Ubuntu" in report["guest"]["system"], "Ubuntu guest")
        if on_ready is not None:
            on_ready()
        sock.settimeout(25)
        if interactive:
            expect_ok("fixture_attach_camera")
            inventory = api.get("/v1/devices")
            require(inventory["profile"] == "simulation", "simulator API ready")
            report["interactive"] = True
            return report
        report["internet"] = expect_ok("internet_check")
        require(report["internet"]["http_status"] == 200 and report["internet"]["noble_release"],
                "HTTPS from the guest to Ubuntu archive over NAT")
        unauthorized_code, _ = api.request("/v1/devices", authorized=False)
        require(unauthorized_code == 401, "API token required")
        report["initial_devices"] = api.get("/v1/devices")
        require([d["id"] for d in report["initial_devices"]["devices"]] == ["drive"], "initial discovery")
        set_mode_path = action_path("front-camera", "camera.set_mode")
        initial_api = api.get("/openapi.json")
        require(set_mode_path not in initial_api["paths"], "camera absent from initial OpenAPI")
        expect_ok("fixture_attach_camera")
        snapshot = api.get("/v1/devices")
        camera, = [d for d in snapshot["devices"] if d["kind"] == "camera"]
        drive, = [d for d in snapshot["devices"] if d["kind"] == "drive"]
        attached_api = api.get("/openapi.json")
        schema = attached_api["paths"][set_mode_path]["post"]["requestBody"]["content"]["application/json"]["schema"]
        require(schema["properties"]["generation"]["const"] == camera["generation"], "active camera schema")
        require(schema["properties"]["arguments"]["properties"]["mode"]["enum"] == ["320x240", "640x480"],
                "camera modes come from the adapter")
        expected = {"device_id": camera["id"], "generation": camera["generation"],
                    "operation": "camera.set_mode", "arguments": {"mode": "640x480"}}
        if use_ollama:
            report["model"], action, report["model_performance"] = choose_action(snapshot)
            require(action == expected, f"model chose the requested camera operation: {action}")
        else:
            action = expected
            report["model"] = None
        if integrated:
            from robot_workflow import CAMERA_SKILL, mcp_submit
            correlation = str(uuid4())
            before_code, before = api.invoke({**action, "snapshot_id": snapshot["snapshot_id"],
                                              "operation": "camera.status", "arguments": {}})
            require(before_code == 200 and before["result"]["mode"] == "320x240", "camera before MCP")
            submitted = mcp_submit(run, correlation)
            require(submitted["generation"] == camera["generation"], "MCP used the discovered camera")
            require(submitted["task"]["response"] == {"result": {"mode": "640x480"}}, "MCP camera effect")
            report["workflow"] = {
                "correlation_id": correlation,
                "skill": CAMERA_SKILL,
                "snapshot_id": submitted["snapshot_id"],
                "generation": submitted["generation"],
                "arguments": action["arguments"],
                "camera_before": before["result"],
                "task": submitted["task"],
            }
            snapshot = api.get("/v1/devices")
        action = {**action, "snapshot_id": snapshot["snapshot_id"]}
        report["action"] = action
        if not integrated:
            require(api.invoke(action) == (200, {"result": {"mode": "640x480"}}), "camera configured through HTTP")
        readback = {**action, "operation": "camera.status", "arguments": {}}
        status, data = api.invoke(readback)
        require(status == 200, "camera status through HTTP")
        report["camera_readback"] = data["result"]
        require(report["camera_readback"] == {"mode": "640x480"}, "camera configuration readback")
        if integrated:
            report["task"] = report["workflow"]["task"]
        else:
            scheduled = {"request_id": str(uuid4()), **readback}
            status, accepted = api.request("/v1/tasks", scheduled)
            require(status == 202 and accepted["id"] == scheduled["request_id"], "durable task ID")
            for _ in range(40):
                task = api.get("/v1/tasks/" + accepted["id"])
                if task["status"] not in {"accepted", "running", "cancelling"}:
                    break
                time.sleep(0.05)
            require(task["status"] == "succeeded" and task["response"] == {"result": {"mode": "640x480"}},
                    "durable camera readback")
            status, same = api.request("/v1/tasks", scheduled)
            require(status == 202 and same == task, "task submission replay is idempotent")
            report["task"] = task
        source_id = str(uuid4())
        request_id = {"request_id": source_id, "device_id": camera["id"], "generation": camera["generation"],
                      "operation": "camera.status", "arguments": {}, "snapshot_id": str(uuid4())}
        code, _ = api.request("/v1/tasks", request_id)
        require(code == 202, "accept task with expired fixture snapshot")

        def settled(task_id):
            for _ in range(80):
                receipt = api.get(f"/v1/tasks/{task_id}")
                if receipt["status"] in ("failed", "succeeded"):
                    return receipt
                time.sleep(0.075)
            raise TimeoutError("Guest task did not complete")

        failed = settled(source_id)
        require(failed["response"] == {"error": "expired_snapshot"} and failed["retry"]["available"],
                "retry offered for expired snapshot")
        retry = f"/v1/tasks/{source_id}/retry"
        code, attempt = api.request(retry, method="POST")
        require(code == 202 and attempt["id"] != source_id and attempt["retry_of"] == source_id,
                "retry has a separate durable ID")
        retried = settled(attempt["id"])
        require(retried["response"] == {"result": {"mode": "640x480"}}, "retry reads the current camera")
        require(api.request(retry, method="POST") == (202, retried), "retry replay returns exactly the same receipt")
        previous = api.get(f"/v1/tasks/{source_id}")
        require(previous["response"] == failed["response"] and previous["retry"]["attempt_id"] == attempt["id"],
                "retry preserves original failure and links the new ID")
        report["retry"] = {"original": previous, "attempt": retried}
        invalid = {"device_id": drive["id"], "generation": drive["generation"],
                   "snapshot_id": snapshot["snapshot_id"],
                   "operation": "drive.move", "arguments": {"distance_m": 1}}
        invalid_move_code, report["invalid_move"] = api.invoke(invalid)
        require(invalid_move_code == 400 and report["invalid_move"] == {"error": "invalid_arguments"},
                "movement bounds")
        stationary = {**invalid, "operation": "drive.status", "arguments": {}}
        report["drive_state"] = expect_ok("invoke", command=stationary)
        require(report["drive_state"] == {"position_m": 0.0}, "drive has not moved")
        planned = {**stationary, "operation": "drive.plan_to", "arguments": {"x_m": 1.2}}
        code, plan = api.invoke(planned)
        require(code == 200 and plan["result"]["pose"]["x_m"] == 0
                and len(plan["result"]["distances_m"]) == 3
                and abs(sum(plan["result"]["distances_m"]) - 1.2) < 0.0001, "bounded virtual path")
        stop = {**stationary, "operation": "drive.emergency_stop"}
        stop_code, stopped = api.invoke(stop)
        require(stop_code == 200 and stopped == {"result": {"stopped": True}}, "virtual emergency stop")
        bounded = {**invalid, "arguments": {"distance_m": 0.25}}
        stopped_move_code, stopped_move = api.invoke(bounded)
        require(stopped_move_code == 409 and stopped_move == {"error": "emergency_stop_active"},
                "latched virtual drive")
        pose_code, pose_after_stop = api.invoke(stationary)
        require(pose_code == 200 and pose_after_stop == {"result": {"position_m": 0.0}}, "no motion after stop")
        report["stopped_move"] = stopped_move
        report["navigation"] = {"plan": plan["result"], "stop_latched": stopped["result"]["stopped"],
                                "position_after_stop_m": pose_after_stop["result"]["position_m"]}
        if integrated:
            report["workflow"]["readback"] = {
                "camera": report["camera_readback"],
                "position_m": pose_after_stop["result"]["position_m"],
                "stop_latched": stopped["result"]["stopped"],
                "plan": plan["result"],
                "move_after_stop_status": stopped_move_code,
            }
            expect_ok("stop")
            return report
        restart = {**stationary, "operation": "drive.reset_stop"}
        require(api.invoke(restart) == (200, {"result": {"stopped": False}}), "operator reset in simulation")
        for index in range(1, 17):
            advance = {**bounded, "arguments": {"distance_m": 0.5}}
            require(api.invoke(advance) == (200, {"result": {"position_m": index * 0.5}}), "advance in workspace")
        code, boundary = api.invoke(bounded)
        require(code == 409 and boundary["error"] == "outside_workspace"
                and boundary["position_m"] == 8.0, "refuse crossing workspace boundary")
        require(api.invoke(stationary) == (200, {"result": {"position_m": 8.0}}), "read back workspace boundary")
        report["navigation"]["workspace_limit"] = boundary
        report["workspace_limit_status"] = code
        expect_ok("fixture_detach_camera")
        detached_api = api.get("/openapi.json")
        require(set_mode_path not in detached_api["paths"], "camera operation removed from OpenAPI")
        removed_code, report["removed_camera"] = api.invoke(action)
        require(removed_code == 404 and report["removed_camera"] == {"error": "device_unavailable"}, "removed device")
        expect_ok("fixture_attach_camera")
        reattached_api = api.get("/openapi.json")
        stale_code, report["stale_command"] = api.invoke(action)
        require(stale_code == 409 and report["stale_command"] == {"error": "stale_generation"}, "reattached device")
        report["api"] = {
            "unauthorized_status": unauthorized_code,
            "revisions": [x["x-device-revision"] for x in (initial_api, attached_api, detached_api, reattached_api)],
            "camera_operation": set_mode_path,
            "camera_removed_status": removed_code,
            "stale_generation_status": stale_code,
            "invalid_move_status": invalid_move_code,
            "virtual_stop_status": stop_code,
            "stopped_move_status": stopped_move_code,
        }
        for name, document in (("initial", initial_api), ("attached", attached_api),
                               ("detached", detached_api), ("reattached", reattached_api)):
            (run / f"openapi-{name}.json").write_text(json.dumps(document, indent=2) + "\n")
        if not leave_running:
            expect_ok("stop")
    return report


def device_contract(report):
    return {
        "camera_readback": report["camera_readback"],
        "task_result": {key: report["task"][key] for key in ("status", "response")},
        "virtual_drive": report["navigation"],
        "http": report["api"],
    }


def validation_receipt(report, accel, commit):
    return {
        "commit": commit,
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "environment": f"Ubuntu QEMU/{accel.upper()} simulation",
        "ubuntu_image_sha256": report["image_sha256"],
        "selection": "local-model" if report["model"] else "fixed-fixture",
        "local_model": report["model"],
        **device_contract(report),
    }


def rejection_receipt(report, accel, commit, run_id):
    api = report["api"]
    original = report["retry"]["original"]
    cases = {
        "invalid_move": {"http": api["invalid_move_status"], "response": report["invalid_move"]},
        "workspace_limit": {"http": report["workspace_limit_status"], "response": report["navigation"]["workspace_limit"]},
        "stop_latched": {"http": api["stopped_move_status"], "response": report["stopped_move"],
                         "position_after_stop_m": report["navigation"]["position_after_stop_m"]},
        "removed_camera": {"http": api["camera_removed_status"], "response": report["removed_camera"]},
        "stale_camera_command": {"http": api["stale_generation_status"], "response": report["stale_command"]},
        "expired_snapshot": {"task_status": original["status"], "response": original["response"]},
    }
    canonical = json.dumps(cases, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return {
        "schema_version": 1,
        "commit": commit,
        "source_files_sha256": {
            name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
            for name in ("vm_smoke.py", "robot_runtime.py", "robot_api.py", "robot_tasks.py")
        },
        "run_id": run_id,
        "validated_at": datetime.now(timezone.utc).isoformat(),
        "environment": f"Ubuntu QEMU/{accel.upper()} simulation",
        "ubuntu_image_sha256": report["image_sha256"],
        "expired_snapshot_task_id": original["id"],
        "stable_fields_sha256": hashlib.sha256(canonical).hexdigest(),
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama", action="store_true", help="Use the already running host Huihui")
    parser.add_argument("--api-port", type=int, help="Host loopback port for the guest API")
    parser.add_argument("--serve", action="store_true", help="Keep the verified VM API running until interrupted")
    parser.add_argument("--interactive", action="store_true", help="Open a clean simulator for skill work")
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="kvm", help="QEMU accelerator")
    parser.add_argument("--validation-output", type=Path, help="Write a public receipt without tokens or local paths")
    parser.add_argument("--check-validation", type=Path, help="Compare the observed API results with a saved receipt")
    parser.add_argument("--rejections-output", type=Path, help="Write replayed simulated refusals and a stable digest")
    parser.add_argument("--source-commit", help="Full Git commit when running a release ZIP without .git")
    parser.add_argument("--integrated", action="store_true", help="Carry the MCP camera task into a Robot X checkpoint")
    parser.add_argument("--workflow-output", type=Path, help="Write the portable integrated workflow receipt")
    parser.add_argument("--check-workflow", type=Path, help="Compare integrated results with a published workflow receipt")
    args = parser.parse_args()
    if args.interactive and (args.ollama or args.integrated or args.validation_output or args.check_validation or args.rejections_output):
        parser.error("--interactive opens a simulator without running the verification scenario")
    args.serve = args.serve or args.interactive
    if args.integrated and (args.serve or args.validation_output or args.check_validation or args.rejections_output):
        parser.error("--integrated uses its own result.json and shuts down both guests")
    if (args.workflow_output or args.check_workflow) and not args.integrated:
        parser.error("Workflow reports require --integrated")
    revision = args.source_commit
    if revision is None and (args.validation_output or args.rejections_output and (ROOT / ".git").exists()):
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if revision is not None and (len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision)):
        parser.error("--source-commit must be a full lowercase Git SHA")
    require(platform.machine() == "x86_64", "x86-64 test host")
    image = available_image(ROOT / ".images" / IMAGE, ROOT / ".runs")
    digest = checked_image(image)
    run = ROOT / ".runs" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run.mkdir(parents=True, mode=0o700)
    print(f"Run artifacts: {run}", flush=True)
    if args.api_port is None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            args.api_port = sock.getsockname()[1]
    else:
        require(0 < args.api_port <= 65535, "valid loopback port")
    api_token = token_hex(24)
    api = GuestApi(run, args.api_port, api_token)
    (run / "api-token").write_text(api_token + "\n")
    (run / "api-url").write_text(api.base_url + "\n")
    process = None
    started = time.monotonic()
    ready_timeout = 240 if args.accel == "tcg" else 120
    startup = {
        "schema_version": 1, "accelerator": args.accel, "ubuntu_image_sha256": digest,
        "stage": "control_socket_pending", "verification_phase": "prepare_guest", "outcome": "pending",
        "readiness_timeout_seconds": ready_timeout, "socket_seconds": None, "ready_seconds": None, "failure": None,
    }

    def keep_receipt():
        try:
            write_startup_receipt(run, startup, process, started)
        except OSError:
            print("Could not write Ubuntu startup receipt", file=sys.stderr)

    def mark_ready():
        startup["stage"] = "ready"
        startup["verification_phase"] = "guest_checks"
        startup["ready_seconds"] = round(time.monotonic() - started, 3)
        keep_receipt()

    try:
        keep_receipt()
        prepare_guest(run, image, api_token)
        startup["verification_phase"] = "launch_qemu"
        with (run / "qemu.log").open("w") as log:
            process = subprocess.Popen(
                guest_command(args.api_port, args.accel, require_firmware().drives(run)), cwd=run, stdout=log, stderr=log,
                start_new_session=os.environ.get("ROBOT_STUDIO_JOB") != "1",
            )
            started = time.monotonic()
            startup["verification_phase"] = "control_socket"
            keep_receipt()
            with connect_guest(run, process, ready_timeout=ready_timeout) as sock:
                startup["stage"] = "guest_ready_pending"
                startup["verification_phase"] = "wait_for_guest"
                startup["socket_seconds"] = round(time.monotonic() - started, 3)
                keep_receipt()
                report = exercise_guest(run, sock, args.ollama, api, args.serve, args.integrated,
                                        interactive=args.interactive,
                                        on_ready=mark_ready)
                if not args.serve:
                    startup["verification_phase"] = "guest_shutdown"
                    require(process.wait(timeout=45) == 0, "clean guest shutdown")
                if args.integrated:
                    startup["verification_phase"] = "integrated_workflow"
                    from robot_workflow import record_and_recover, verify_workflow
                    report["workflow"]["robot_x"] = record_and_recover(run, report["workflow"], args.accel)
                    if args.check_workflow:
                        expected = json.loads(args.check_workflow.read_text(encoding="utf-8"))
                        verify_workflow(report, expected)
                    if args.workflow_output:
                        receipt = {
                            "accelerator": args.accel,
                            "selection": "local-model" if report["model"] else "fixed-fixture",
                            "workflow": report["workflow"],
                        }
                        args.workflow_output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
                report["image_sha256"] = digest
                (run / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
                if args.check_validation or args.validation_output:
                    startup["verification_phase"] = "check_contract"
                if args.check_validation:
                    expected = json.loads(args.check_validation.read_text(encoding="utf-8"))
                    for key, observed in device_contract(report).items():
                        require(expected.get(key) == observed, f"receipt mismatch for {key}")
                if args.validation_output:
                    receipt = validation_receipt(report, args.accel, revision)
                    args.validation_output.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
                                                      encoding="utf-8")
                if args.rejections_output:
                    receipt = rejection_receipt(report, args.accel, revision, run.name)
                    args.rejections_output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
                if args.serve:
                    startup["verification_phase"] = "live_session"
                    startup["outcome"] = "serving"
                    keep_receipt()
                    print(f"API ready: {api.base_url} (credential: {run / 'api-token'})", flush=True)
                    if args.interactive and os.environ.get("ROBOT_STUDIO_JOB") == "1":
                        def watch_parent():
                            if sys.stdin.readline() in ("stop\n", "") and process.poll() is None:
                                sock.sendall(b'{"op":"stop"}\n')
                        Thread(target=watch_parent, daemon=True).start()
                    try:
                        require(process.wait() == 0, "guest shutdown")
                    except KeyboardInterrupt:
                        sock.sendall(b'{"op":"stop"}\n')
                        require(process.wait(timeout=45) == 0, "clean guest shutdown on interrupt")
        startup["outcome"] = "passed"
    except (Exception, KeyboardInterrupt) as error:
        startup["outcome"] = "failed"
        if isinstance(error, KeyboardInterrupt):
            startup["outcome"] = startup["failure"] = "interrupted"
        elif isinstance(error, (TimeoutError, subprocess.TimeoutExpired)) or isinstance(error.__cause__, TimeoutError):
            startup["failure"] = "timeout"
        elif process is not None and process.poll() not in (0, None):
            startup["failure"] = "qemu_exited"
        else:
            startup["failure"] = "protocol_or_io_error"
        raise
    finally:
        # Snapshot before terminating an owned guest, independently of its cleanup signal.
        keep_receipt()
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
