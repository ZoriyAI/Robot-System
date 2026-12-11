"""Device registry and command dispatcher used by the isolated guest."""

import argparse
from contextlib import nullcontext
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
from threading import Lock
import time
from urllib.error import URLError
from urllib.request import urlopen

from robot_api import serving
from robot_tasks import ADAPTER_TIMEOUT_SECONDS, TaskQueue


class Rejected(ValueError):
    """The request did not match an active device capability."""


@dataclass
class Camera:
    kind = "camera"
    modes = ("320x240", "640x480")
    mode: str = "320x240"

    def capabilities(self):
        return [
            {"operation": "camera.status", "arguments": {}},
            {"operation": "camera.set_mode", "arguments": {
                "mode": {"type": "string", "enum": list(self.modes)},
            }},
        ]

    def invoke(self, operation, args, control=None):
        if operation == "camera.status" and args == {}:
            return {"mode": self.mode}
        if operation != "camera.set_mode":
            raise Rejected("unsupported_action")
        if set(args) != {"mode"} or args["mode"] not in self.modes:
            raise Rejected("invalid_arguments")
        if control is not None:
            control.checkpoint(commit=True)
        self.mode = args["mode"]
        return {"mode": self.mode}


@dataclass
class Drive:
    kind = "drive"
    max_distance_m = 0.5
    position_m: float = 0.0
    stopped: bool = False

    def capabilities(self):
        return [
            {"operation": "drive.status", "arguments": {}},
            {"operation": "drive.safety_status", "arguments": {}},
            {"operation": "drive.emergency_stop", "arguments": {}},
            {"operation": "drive.reset_stop", "arguments": {}},
            {"operation": "drive.plan_to", "arguments": {
                "x_m": {"type": "number", "minimum": 0, "maximum": 8},
            }},
            {"operation": "drive.move", "arguments": {
                "distance_m": {"type": "number", "minimum": 0, "maximum": self.max_distance_m},
            }},
        ]

    def invoke(self, operation, args, control=None):
        if operation == "drive.status" and args == {}:
            return {"position_m": self.position_m}
        if operation == "drive.safety_status" and args == {}:
            return {"stopped": self.stopped}
        if operation == "drive.emergency_stop" and args == {}:
            if control is not None:
                control.checkpoint(commit=True)
            self.stopped = True
            return {"stopped": True}
        if operation == "drive.reset_stop" and args == {}:
            if control is not None:
                control.checkpoint(commit=True)
            self.stopped = False
            return {"stopped": False}
        if operation == "drive.plan_to":
            target = args.get("x_m")
            if (set(args) != {"x_m"} or type(target) not in (int, float)
                    or not self.position_m <= target <= 8 or not math.isfinite(target)):
                raise Rejected("invalid_arguments")
            distance = target - self.position_m
            steps = math.ceil(distance / self.max_distance_m)
            distances = []
            for index in range(steps):
                if control is not None:
                    control.checkpoint()
                distances.append(min(self.max_distance_m, distance - index * self.max_distance_m))
            return {"pose": {"x_m": self.position_m, "y_m": 0.0}, "target_x_m": target,
                    "distances_m": distances}
        if operation != "drive.move":
            raise Rejected("unsupported_action")
        distance = args.get("distance_m")
        if set(args) != {"distance_m"} or type(distance) not in (int, float):
            raise Rejected("invalid_arguments")
        if not 0.0 <= distance <= self.max_distance_m or not math.isfinite(distance):
            raise Rejected("invalid_arguments")
        if self.stopped:
            raise Rejected("emergency_stop_active")
        if control is not None:
            control.checkpoint(commit=True)
        self.position_m += distance
        return {"position_m": self.position_m}


class Registry:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = Lock()
        self.devices = {}
        self.revision = 0
        self.valid_until = 0.0

    def attach(self, device_id, adapter):
        with self.lock:
            self.revision += 1
            self.devices[device_id] = (self.revision, adapter)
            self.valid_until = 0.0

    def detach(self, device_id):
        with self.lock:
            self.devices.pop(device_id, None)
            self.revision += 1
            self.valid_until = 0.0

    def snapshot(self):
        with self.lock:
            self.valid_until = self.clock() + 45
            return {
                "profile": "simulation",
                "revision": self.revision,
                "devices": [
                    {
                        "id": device_id,
                        "generation": generation,
                        "kind": adapter.kind,
                        "capabilities": [
                            {**capability, "task_timeout_seconds": (None if capability["operation"]
                                                                  == "drive.emergency_stop" else ADAPTER_TIMEOUT_SECONDS)}
                            for capability in adapter.capabilities()
                        ],
                    }
                    for device_id, (generation, adapter) in sorted(self.devices.items())
                ],
            }

    def invoke(self, command, control=None):
        fields = {"device_id", "generation", "operation", "arguments"}
        if not isinstance(command, dict) or command.keys() != fields:
            raise Rejected("invalid_command")
        device_id = command["device_id"]
        generation = command["generation"]
        operation = command["operation"]
        args = command["arguments"]
        if type(device_id) is not str or type(generation) is not int:
            raise Rejected("invalid_command")
        if type(operation) is not str or type(args) is not dict:
            raise Rejected("invalid_command")
        with self.lock:
            current = self.devices.get(device_id)
            if current is None:
                raise Rejected("device_unavailable")
            if current[0] != generation:
                raise Rejected("stale_generation")
            emergency = isinstance(current[1], Drive) and operation == "drive.emergency_stop"
            if not emergency and not self.clock() < self.valid_until:
                raise Rejected("expired_snapshot")
            if control is None:
                return current[1].invoke(operation, args)
            control.checkpoint()
            return current[1].invoke(operation, args, control)


def serve(channel, registry):
    ready = {"event": "ready", "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip()}
    ready["kernel"] = os.uname().release
    ready["system"] = Path("/etc/os-release").read_text().splitlines()[0]

    def send(record):
        channel.write(json.dumps(record, allow_nan=False).encode() + b"\n")
        channel.flush()

    send(ready)
    while raw := channel.readline(16_385):
        if len(raw) > 16_384 or not raw.endswith(b"\n"):
            raise ValueError("invalid transport frame")
        try:
            request = json.loads(raw)
            if not isinstance(request, dict):
                raise Rejected("invalid_request")
            match request:
                case {"op": "snapshot"}:
                    result = registry.snapshot()
                # The fixture supervisor has exclusive access to the transport.
                # Only its invoke branch accepts parsed model output.
                case {"op": "fixture_attach_camera"}:
                    registry.attach("front-camera", Camera())
                    result = registry.snapshot()
                case {"op": "fixture_detach_camera"}:
                    registry.detach("front-camera")
                    result = registry.snapshot()
                case {"op": "internet_check"}:
                    url = "https://archive.ubuntu.com/ubuntu/dists/noble/Release"
                    with urlopen(url, timeout=12) as response:
                        release = response.read(4096).decode()
                        result = {
                            "url": response.url,
                            "http_status": response.status,
                            "noble_release": "Codename: noble" in release,
                        }
                case {"op": "invoke", "command": command}:
                    result = registry.invoke(command)
                case {"op": "stop"}:
                    send({"ok": True, "result": "stopped"})
                    return
                case _:
                    raise Rejected("invalid_request")
            send({"ok": True, "result": result})
        except Rejected as failure:
            send({"ok": False, "error": str(failure)})
        except (UnicodeError, json.JSONDecodeError):
            send({"ok": False, "error": "invalid_json"})
        except (TimeoutError, URLError) as failure:
            send({"ok": False, "error": "network_unavailable", "detail": str(failure)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=Path, required=True)
    parser.add_argument("--api-token-file", type=Path, required=True)
    parser.add_argument("--task-db", type=Path, help="Persist authenticated task submissions in this guest")
    args = parser.parse_args()
    token = args.api_token_file.read_bytes().strip()
    if len(token) < 32:
        parser.error("API token is missing or too short")
    registry = Registry()
    registry.attach("drive", Drive())
    queue = TaskQueue(args.task_db, registry.invoke, Rejected) if args.task_db else nullcontext()
    with args.port.open("r+b", buffering=0) as port, queue as tasks:
        with serving(registry, token, Rejected, ("0.0.0.0", 8080), tasks):
            serve(port, registry)
