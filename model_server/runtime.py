"""Guest controller for a single, memory-capped llama.cpp engine."""

from contextlib import contextmanager
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import Request, urlopen
import argparse
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory
import threading
import time
import uuid

if __package__:
    from . import hub_import as hub
else:
    import hub_import as hub

HERE = Path(__file__).resolve().parent
DATA = Path("/var/lib/robot-model-server")
UNIT = "robot-model-engine.service"
ENGINE = "http://127.0.0.1:18081"
PORT = 8788
GIB = 1024**3
CHUNK = 1024**2
DISK_RESERVE = 256 * CHUNK
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,55}")
DIGEST = re.compile(r"[a-f0-9]{64}")
KNOWN_INCOMPATIBLE = {"glm4moelite"}
QWEN3_4B_SHA256 = "85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9"
CSP = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
ASSETS = {"/": ("dashboard.html", "text/html"), "/dashboard.css": ("dashboard.css", "text/css"),
          "/dashboard.js": ("dashboard.js", "text/javascript")}


class Conflict(ValueError):
    pass


def atomic_json(path, value):
    temp = path.with_name(f".{path.name}-{uuid.uuid4().hex}")
    with temp.open("x", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False)
        output.flush()
        os.fsync(output.fileno())
    temp.replace(path)


def read_json(path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def model_id(value):
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise ValueError("Use a model ID with letters a–z, numbers or hyphens.")
    return value


def memory():
    names = {"MemTotal", "MemAvailable"}
    return {key: int(value.split()[0]) * 1024
            for key, _, value in (row.partition(":") for row in Path("/proc/meminfo").read_text().splitlines())
            if key in names}


def memory_estimate(weight_bytes, context):
    # Conservative reserve for context, backend buffers and graph memory.
    return weight_bytes + 3 * GIB + context * 512 * 1024


def memory_budget(cap, available):
    return max(0, min(cap, available - 2 * GIB))


def choose_memory(weight_bytes, context, cap, available):
    base = memory_estimate(weight_bytes, context)
    ceiling = memory_budget(cap, available)
    if base > ceiling:
        raise ValueError(f"Model and context need an estimated {base / GIB:.1f} GiB. "
                         f"Current engine budget is {max(0, ceiling) / GIB:.1f} GiB.")
    return base + weight_bytes <= ceiling


def model_context(value):
    if type(value) is not int or not 1024 <= value <= 32768:
        raise ValueError("Choose a context between 1024 and 32768 tokens.")
    return value


def select_repack(model, threads, memory_allows_repack, preference, cpu_description):
    if not memory_allows_repack or preference == "off":
        return False
    tested = (threads == 8 and "i5-13400F" in cpu_description and
              model["files"][0]["sha256"] == QWEN3_4B_SHA256)
    # This exact CPU, GGUF and thread count had higher decode throughput without repacking.
    return not tested


def timing_fixture(workload):
    if workload == "repeated-json":
        record = {"device": "camera", "mode": "stream", "state": "ready"}
        expected = {"records": [record] * 8}
        prompt = "Copy the complete JSON object below. Keep every record and field. Return only the JSON.\n"
        return prompt + json.dumps(expected, separators=(",", ":")), expected
    if workload == "registry":
        records = [{"id": f"probe-{n:03d}", "device": f"camera-{n % 4}", "driver": "virtio", "fallback": "uvc",
                    "width": 640 + n % 3 * 160, "epoch": n, "status": "ready"} for n in range(44)]
        prompt = "Return only the exact JSON object for probe-031 from this registry. Copy every field and value.\n"
        return prompt + "\n".join(json.dumps(record, separators=(",", ":")) for record in records), records[31]
    raise ValueError("Choose a measurement workload.")


def timing_result(completion, expected):
    message = completion["choices"][0]["message"].get("content") or ""
    message = re.sub(r"^```(?:json)?\s*|\s*```$", "", message.strip(), flags=re.IGNORECASE)
    try:
        exact = json.loads(message) == expected
    except ValueError:
        exact = False
    timings = completion.get("timings", {})
    metrics = {key: measurement_number(timings.get(key)) for key in
               ("prompt_per_second", "predicted_per_second", "prompt_ms", "predicted_ms")}
    usage = completion.get("usage", {})
    return {**metrics, "exact": exact, "input_tokens": usage.get("prompt_tokens"),
            "output_tokens": usage.get("completion_tokens")}


def measurement_number(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def sum_measurements(records, key):
    values = [measurement_number(record.get(key)) for record in records]
    return sum(values) if all(value is not None for value in values) else None


def matching_call(message, name, expected):
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 1 or not isinstance(calls[0], dict):
        return None
    call = calls[0]
    function = call.get("function")
    call_id = call.get("id")
    if (call.get("type") != "function" or not isinstance(call_id, str) or not call_id
            or not isinstance(function, dict) or function.get("name") != name):
        return None
    try:
        args = json.loads(function.get("arguments"))
    except (TypeError, ValueError):
        return None
    if args == expected and all(type(args[key]) is type(value) for key, value in expected.items()):
        return call
    return None


def camera_tool_measurement(complete):
    # Tool calls are scored against a synthetic fixture and never dispatched to a robot.
    fixture = {"camera_id": "front-camera", "width": 640, "revision": "mount-83a"}
    target = {**fixture, "width": fixture["width"] + 160}
    read_name, update_name = "get_camera_mode", "set_camera_width"
    tools = [
        {"type": "function", "function": {"name": name, "description": description,
         "parameters": {"type": "object", "properties": {key: {"type": kind} for key, kind in fields.items()},
                        "required": list(fields), "additionalProperties": False}}}
        for name, description, fields in (
            (read_name, "Read the camera width and its current configuration revision.", {"camera_id": "string"}),
            (update_name, "Update the width using the configuration revision from the read.",
             {"camera_id": "string", "width": "integer", "revision": "string"}),
        )
    ]
    messages = [{"role": "user", "content": "Call get_camera_mode using the exact camera_id 'front-camera'. "
                 "After receiving the result, call set_camera_width with the same camera_id, its current width "
                 "plus 160 pixels, and the exact revision from the read."}]
    first = complete(messages, tools=tools)
    call = matching_call(first["choices"][0]["message"], read_name, {"camera_id": fixture["camera_id"]})
    completions = [first]
    checks = {"read": call is not None, "update": None}
    if call:
        messages = [*messages, {"role": "assistant", "content": "", "tool_calls": [call]},
                    {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(fixture)}]
        second = complete(messages, tools=tools)
        update = matching_call(second["choices"][0]["message"], update_name, target)
        checks["update"] = update is not None and update["id"] != call["id"]
        completions.append(second)

    timings = [item.get("timings", {}) for item in completions]
    usage = [item.get("usage", {}) for item in completions]
    result = {"checks": checks, "exact": all(checks.values()),
              "input_tokens": sum_measurements(usage, "prompt_tokens"),
              "output_tokens": sum_measurements(usage, "completion_tokens")}
    for phase in ("prompt", "predicted"):
        duration = sum_measurements(timings, phase + "_ms")
        tokens = sum_measurements(timings, phase + "_n")
        result[phase + "_ms"] = duration
        result[phase + "_per_second"] = tokens * 1000 / duration if tokens is not None and duration else None
    return result


def gguf_architecture(path, allow_metadata_only=False, expected_part=None):
    with path.open("rb") as source:
        size = path.stat().st_size

        def read(n):
            data = source.read(n)
            if len(data) != n:
                raise ValueError("Truncated GGUF metadata.")
            return data

        def number(fmt):
            return struct.unpack("<" + fmt, read(struct.calcsize("<" + fmt)))[0]

        def skip(n):
            if source.tell() + n > size:
                raise ValueError("Truncated GGUF metadata.")
            source.seek(n, os.SEEK_CUR)

        def string(limit):
            n = number("Q")
            if n > limit:
                raise ValueError("Invalid GGUF metadata string.")
            return read(n).decode("utf-8")

        simple = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}

        def discard(kind):
            if kind in simple:
                skip(simple[kind])
            elif kind == 8:
                skip(number("Q"))
            elif kind == 9:
                member, count = number("I"), number("Q")
                if member in simple:
                    skip(simple[member] * count)
                elif member == 8 and count <= 2_000_000:
                    for _ in range(count):
                        skip(number("Q"))
                else:
                    raise ValueError("Unsupported GGUF metadata array.")
            else:
                raise ValueError("Unsupported GGUF metadata type.")

        if read(4) != b"GGUF" or number("I") not in (2, 3):
            raise ValueError("Expected a GGUF v2 or v3 model file.")
        tensors, entries = number("Q"), number("Q")
        if entries > 65_536 or (tensors == 0 and not allow_metadata_only):
            raise ValueError("Invalid GGUF header.")
        arch = None
        split = {}
        for _ in range(entries):
            key, kind = string(1024), number("I")
            if key == "general.architecture" and kind == 8:
                arch = string(128)
                if not re.fullmatch(r"[a-zA-Z0-9_.-]+", arch):
                    raise ValueError("Invalid GGUF architecture.")
                if arch in KNOWN_INCOMPATIBLE:
                    raise ValueError(f"This llama.cpp build cannot load {arch}. Use a llama.cpp GGUF export.")
                if expected_part is None:
                    return arch
            elif expected_part is not None and key in ("split.no", "split.count") and kind in (2, 4):
                split[key] = number("H" if kind == 2 else "I")
            else:
                discard(kind)
        if not arch and (expected_part is None or expected_part[0] == 0):
            raise ValueError("GGUF architecture is missing.")
        if arch and arch.lower() == "clip":
            raise hub.ImportIssue("gguf_model", "Choose a language model instead of a vision projector.")
        index, count = expected_part
        defaults = {"split.no": 0, "split.count": 1} if count == 1 else {}
        if (split.get("split.no", defaults.get("split.no")), split.get("split.count", defaults.get("split.count"))) != (index, count):
            raise hub.ImportIssue("gguf_parts", "The GGUF header does not match the complete model parts. Select the full model.")
        if tensors:
            read(24)  # A nonempty GGUF must contain a tensor table after its metadata.
        return arch


def copy_weight(source, target, size, advance, expected=None):
    hasher = hashlib.sha256()
    remaining = size
    with target.open("xb") as output:
        while remaining:
            chunk = source.read(min(remaining, CHUNK))
            if not chunk:
                raise hub.ImportIssue("gguf_incomplete", "GGUF transfer ended before the declared file size. Retry the transfer.")
            output.write(chunk)
            hasher.update(chunk)
            remaining -= len(chunk)
            advance(len(chunk))
        output.flush()
        os.fsync(output.fileno())
    actual = hasher.hexdigest()
    if expected and actual != expected:
        raise hub.ImportIssue("gguf_digest", "GGUF SHA-256 does not match the expected file.")
    return actual


class Controller:
    def __init__(self, data):
        self.data = data
        self.lib = data / "models"
        self.lib.mkdir(exist_ok=True)
        self.catalog = {row["id"]: row for row in read_json(HERE / "catalog.json")}
        self.admin_key = (data / "admin.key").read_text().strip()
        self.client_key = (data / "client.key").read_text().strip()
        self.engine_key = (data / "engine.key").read_text().strip()
        self.operation = threading.Lock()
        self.request = threading.Lock()
        self.state_lock = threading.Lock()
        self.job = None
        self.switching = False

    def library(self):
        return [read_json(folder / "manifest.json") for folder in sorted(self.lib.iterdir())
                if SLUG.fullmatch(folder.name) and (folder / "manifest.json").is_file()]

    def installed(self, ident):
        path = self.lib / model_id(ident) / "manifest.json"
        if not path.is_file():
            raise ValueError("Download or upload this model first.")
        return read_json(path)

    def engine_json(self, path, body=None, timeout=2):
        headers = {"Authorization": f"Bearer {self.engine_key}", "Content-Type": "application/json"}
        request = Request(ENGINE + path, headers=headers,
                          data=None if body is None else json.dumps(body).encode())
        return urlopen(request, timeout=timeout)

    def current(self):
        try:
            active = read_json(self.data / "active.json")
            if not active:
                return None
            with self.engine_json("/v1/models", timeout=0.8) as source:
                return active if [entry["id"] for entry in json.load(source)["data"]] == [active["id"]] else None
        except (OSError, KeyError, ValueError, TypeError):
            return None

    def status(self):
        with self.state_lock:
            job = self.job.copy() if self.job else None
            switching = self.switching
        return {"active": None if switching else self.current(), "job": job, "switching": switching,
                "models": self.library(), "catalog": [{key: row[key] for key in ("id", "name", "bytes")}
                                                       for row in self.catalog.values()],
                "memory": memory(), "disk_available": shutil.disk_usage(self.lib).free,
                "threads": len(os.sched_getaffinity(0))}

    def update(self, **fields):
        with self.state_lock:
            self.job.update(fields)

    def new_job(self, kind, ident, total=0):
        if not self.operation.acquire(blocking=False):
            raise Conflict("A model operation is already running.")
        with self.state_lock:
            self.job = {"kind": kind, "model": ident, "state": "running", "phase": "queued",
                        "done": 0, "total": total, "message": ""}
            self.switching = kind in ("activate", "stop")

    def finish(self, error=None):
        with self.state_lock:
            self.job.update(state="error" if error else "done", message=str(error) if error else "", phase="complete",
                            code=getattr(error, "code", None))
            self.switching = False
        self.operation.release()

    def background(self, action, *args):
        def execute():
            try:
                action(*args)
            except (OSError, ValueError, RuntimeError, HTTPException, subprocess.SubprocessError, KeyError) as error:
                self.finish(error)
            else:
                self.finish()
        threading.Thread(target=execute, daemon=True).start()

    def progress(self, size):
        with self.state_lock:
            self.job["done"] += size

    def resources(self, size, context, sample):
        stats, cap, disk = sample
        estimate = memory_estimate(size, context)
        budget = memory_budget(cap, stats["MemAvailable"])
        max_budget = memory_budget(cap, stats["MemTotal"])
        return {"disk": {"required": size + DISK_RESERVE, "available": disk, "fits": size + DISK_RESERVE <= disk},
                "ram": {"estimated": estimate, "available": stats["MemAvailable"], "budget": budget,
                        "cap": max_budget, "context": context,
                        "fit": "ready" if estimate <= budget else "recheck" if estimate <= max_budget else "short"}}

    def engine_cap(self, stats):
        limit = self.show_unit("EffectiveMemoryMax")
        return int(limit) if limit.isdecimal() else stats["MemTotal"] * 85 // 100

    def preview(self, body):
        context = model_context(body.get("context", 8192))
        source = body.get("source")
        if source == "hub":
            items = hub.inspect_link(body.get("url"))
        elif source == "catalog":
            ident = model_id(body.get("id"))
            if ident not in self.catalog:
                raise ValueError("Choose a model from the pinned catalog.")
            items = [self.catalog[ident]]
        elif source == "file":
            name = hub.upload_identity(body.get("name"))
            size = body.get("bytes")
            if type(size) is not int or not 24 < size <= hub.MAX_WEIGHT_BYTES:
                raise hub.ImportIssue("file_size", "Choose a nonempty GGUF model file up to 1 TiB.")
            items = [{"id": model_id(body.get("id")), "name": name, "bytes": size, "parts": 1}]
        else:
            raise ValueError("Choose the catalog, a model link or a GGUF file.")
        stats = memory()
        sample = stats, self.engine_cap(stats), shutil.disk_usage(self.lib).free
        existing = {model["id"] for model in self.library()}
        variants = []
        for item in items:
            label = {key: item[key] for key in ("id", "name", "bytes", "repo", "revision", "url", "file") if key in item}
            label.update(parts=item.get("parts", len(item.get("files", ()))), stored=item["id"] in existing,
                         **self.resources(item["bytes"], context, sample))
            variants.append(label)
        return {"variants": variants}

    @contextmanager
    def stage(self, ident, size):
        if (self.lib / ident).exists():
            raise hub.ImportIssue("already_stored", "This model is already in the library.")
        if size + DISK_RESERVE > shutil.disk_usage(self.lib).free:
            raise hub.ImportIssue("disk_space", "The guest disk has too little free space. Free space or choose a smaller GGUF.")
        with TemporaryDirectory(prefix=f".incoming-{ident}-", dir=self.lib) as stage:
            self.update(phase="transfer")
            yield Path(stage)

    def register(self, stage, item, files):
        self.update(phase="verify")
        if item.get("source") in ("hub", "file"):
            types = {gguf_architecture(stage / file["name"], allow_metadata_only=len(files) > 1,
                                       expected_part=(index, len(files))) for index, file in enumerate(files)}
            types.discard(None)  # llama.cpp stores architecture metadata in the first shard only.
            if len(types) != 1:
                raise hub.ImportIssue("gguf_parts", "The GGUF parts describe different model architectures.")
            arch = types.pop()
        else:
            arch = gguf_architecture(stage / files[0]["name"], allow_metadata_only=len(files) > 1)
        manifest = {key: item[key] for key in ("id", "name", "bytes")}
        manifest.update(files=files, architecture=arch)
        manifest.update({key: item[key] for key in ("repo", "revision", "source") if key in item})
        atomic_json(stage / "manifest.json", manifest)
        self.sync_directory(stage)
        stage.rename(self.lib / item["id"])
        self.sync_directory(self.lib)

    @staticmethod
    def sync_directory(directory):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def download_item(self, item):
        with self.stage(item["id"], item["bytes"]) as stage:
            files = []
            for entry in item["files"]:
                name = Path(entry["path"]).name
                if item.get("source") == "ollama":
                    url = f"https://registry.ollama.ai/v2/{item['repo']}/blobs/sha256:{entry['sha256']}"
                    response = urlopen(url, timeout=45)
                else:
                    response = hub.open_weight(item["repo"], item["revision"], entry["path"])
                with response as source:
                    sha = copy_weight(source, stage / name, entry["bytes"], self.progress, entry["sha256"])
                    if source.read(1):
                        raise ValueError("The model registry returned extra data beyond the GGUF manifest.")
                files.append({"name": name, "bytes": entry["bytes"], "sha256": sha})
            self.register(stage, item, files)

    def download(self, ident):
        self.download_item(self.catalog[ident])

    def download_link(self, url, ident):
        self.update(phase="inspect")
        item, = hub.inspect_link(url)
        if item["id"] != ident:
            raise hub.ImportIssue("hub_changed", "The selected model changed. Check the link again before adding it.")
        self.update(total=item["bytes"])
        self.download_item(item)

    def upload(self, ident, source, size, expected, name=None):
        with self.stage(ident, size) as stage:
            sha = copy_weight(source, stage / "model.gguf", size, self.progress, expected)
            item = {"id": ident, "name": name or ident, "bytes": size, "source": "file"}
            self.register(stage, item, [{"name": "model.gguf", "bytes": size, "sha256": sha}])

    def systemd(self, action):
        subprocess.run(["sudo", "-n", "/usr/bin/systemctl", action, UNIT], check=True, timeout=35)

    def show_unit(self, prop):
        return subprocess.check_output(["/usr/bin/systemctl", "show", "--value", f"--property={prop}", UNIT],
                                       text=True, timeout=5).strip()

    def stop_engine(self):
        self.update(phase="stop")
        cgroup = self.show_unit("ControlGroup")
        self.systemd("stop")
        events = Path("/sys/fs/cgroup") / cgroup.lstrip("/") / "cgroup.events" if cgroup else None
        if self.show_unit("ActiveState") not in ("inactive", "failed"):
            raise RuntimeError("The previous model service did not stop.")
        if events:
            try:
                populated = "populated 0" not in events.read_text().splitlines()
            except FileNotFoundError:
                populated = False
            if populated:
                raise RuntimeError("The previous model service still owns running processes.")
        atomic_json(self.data / "active.json", None)

    @contextmanager
    def drained(self):
        self.update(phase="drain")
        if not self.request.acquire(timeout=20):
            raise Conflict("A request is still running. Retry after it finishes.")
        try:
            yield
        finally:
            self.request.release()

    def stop(self):
        with self.drained():
            self.stop_engine()

    def launch(self, model, context, performance):
        active = {"id": model["id"], "name": model["name"], "context": context, **performance}
        first_file = self.lib / model["id"] / model["files"][0]["name"]
        atomic_json(self.data / "launch.json", {**active, "file": str(first_file)})
        self.update(phase="load")
        self.systemd("start")
        end = time.monotonic() + 240
        while time.monotonic() < end:
            try:
                with self.engine_json("/v1/models") as source:
                    if [entry["id"] for entry in json.load(source)["data"]] == [model["id"]]:
                        break
            except OSError:
                pass
            if self.show_unit("ActiveState") in ("failed", "inactive"):
                raise RuntimeError("llama.cpp stopped during load. Check the engine journal and GGUF compatibility.")
            time.sleep(1)
        else:
            raise RuntimeError("llama.cpp did not advertise the selected model before the load deadline.")
        self.update(phase="warm")
        request = {"model": model["id"], "messages": [{"role": "user", "content": "Say READY."}],
                   "max_tokens": 12, "temperature": 0, "stream": True,
                   "chat_template_kwargs": {"enable_thinking": False}}
        seen = False
        with self.engine_json("/v1/chat/completions", request, timeout=85) as source:
            for line in source:
                if line.strip() == b"data: [DONE]":
                    if seen:
                        atomic_json(self.data / "active.json", active)
                        return
                    break
                if line.startswith(b"data: "):
                    data = json.loads(line[6:])
                    choices = data.get("choices", [])
                    seen |= any(bool(choice.get("delta", {}).get("content")) for choice in choices)
        raise RuntimeError("The model loaded but the warm-up did not return visible output.")

    def activate(self, model, context, performance):
        stats = memory()
        # The unit has an independent cgroup limit. Avoid stopping a running model for an obviously impossible preset.
        limit = self.engine_cap(stats)
        choose_memory(model["bytes"], context, limit, stats["MemTotal"])
        with self.drained():
            self.stop_engine()
            self.update(phase="memory")
            memory_allows_repack = choose_memory(model["bytes"], context, limit, memory()["MemAvailable"])
            cpu_description = Path("/proc/cpuinfo").read_text()
            repack = select_repack(model, performance["threads"], memory_allows_repack,
                                   performance["repack"], cpu_description)
            try:
                self.launch(model, context, {**performance, "repack": repack,
                                             "repack_preference": performance["repack"]})
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError):
                self.stop_engine()
                raise

    def measure(self, workload):
        tools_workload = workload == "camera-tools"
        if not tools_workload:
            prompt, expected = timing_fixture(workload)
        if self.switching or not self.request.acquire(blocking=False):
            raise Conflict("Model busy. Retry shortly.")
        try:
            if self.switching or not (active := self.current()):
                raise Conflict("Activate a model before measuring it.")
            if workload == "registry" and active["context"] < 3072:
                raise ValueError("The registry test needs at least 3072 context tokens.")
            body = {"model": active["id"],
                    "temperature": 0, "seed": 42, "max_tokens": 192, "cache_prompt": False,
                    "chat_template_kwargs": {"enable_thinking": False}}
            start = time.monotonic()

            def complete(messages, **options):
                timeout = 260 - (time.monotonic() - start)
                if timeout <= 0:
                    raise TimeoutError("The measurement reached its time limit.")
                request = {**body, "messages": messages, **options}
                with self.engine_json("/v1/chat/completions", request, timeout=timeout) as response:
                    return json.load(response)

            if tools_workload:
                result = camera_tool_measurement(complete)
            else:
                result = timing_result(complete([{"role": "user", "content": prompt}]), expected)
            return {**result, "workload": workload, "settings": active,
                    "wall_ms": round(1000 * (time.monotonic() - start), 1)}
        finally:
            self.request.release()


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, controller):
        self.controller = controller
        super().__init__(("127.0.0.1", PORT), Handler)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(60)

    def log_message(self, *args):
        pass

    @property
    def control(self):
        return self.server.controller

    def valid_host(self):
        host = self.headers.get("Host", "")
        host_match = re.fullmatch(r"127\.0\.0\.1:([0-9]{1,5})", host)
        return bool(host_match and 1 <= int(host_match[1]) <= 65535)

    def authorized(self, admin):
        if not self.valid_host():
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin != f'http://{self.headers.get("Host")}':
            return False
        provided = self.headers.get("X-Model-Token", "") if admin else self.headers.get("Authorization", "")
        key = self.control.admin_key if admin else f"Bearer {self.control.client_key}"
        try:
            return secrets.compare_digest(provided, key)
        except TypeError:
            return False

    def headers_for(self, status, content_type, length=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def json(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode()
        self.headers_for(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def length(self, max_size):
        raw = self.headers.get("Content-Length", "")
        if self.headers.get("Transfer-Encoding") or not re.fullmatch(r"[0-9]{1,15}", raw):
            raise ValueError("A bounded Content-Length is required.")
        size = int(raw)
        if not 1 <= size <= max_size:
            raise ValueError("Request size exceeds its limit.")
        return size

    def object_body(self):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Send a JSON object.")
        body = json.loads(self.rfile.read(self.length(2 * CHUNK)))
        if not isinstance(body, dict):
            raise ValueError("Send a JSON object.")
        return body

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.valid_host():
            return self.json(403, {"error": "Use the local SSH tunnel address."})
        if path in ASSETS:
            file, media = ASSETS[path]
            body = (HERE / file).read_bytes()
            self.headers_for(200, f"{media}; charset=utf-8", len(body))
            return self.wfile.write(body)
        if path == "/health":
            return self.json(200, {"status": "ok"})
        if path in ("/manage/status", "/manage/connect") and self.authorized(admin=True):
            if path == "/manage/status":
                return self.json(200, self.control.status())
            active = self.control.current() if not self.control.switching else None
            if active:
                return self.json(200, {"active": active, "key": self.control.client_key})
            return self.json(409, {"error": "Activate a model before exporting the connection."})
        if path == "/v1/models" and self.authorized(admin=False):
            active = self.control.current() if not self.control.switching else None
            return self.json(200, {"object": "list", "data": [{"id": active["id"], "object": "model",
                               "owned_by": "robot-system"}] if active else []})
        return self.json(404, {"error": "Unknown or unauthorized route."})

    def do_PUT(self):
        if not self.authorized(admin=True):
            return self.json(403, {"error": "Dashboard access key required."})
        match = re.fullmatch(r"/manage/upload/([a-z0-9-]{1,56})", self.path)
        if not match:
            return self.json(404, {"error": "Unknown upload route."})
        try:
            ident = model_id(match[1])
            size = self.length(hub.MAX_WEIGHT_BYTES)
            expected = self.headers.get("X-GGUF-SHA256") or None
            if expected and not DIGEST.fullmatch(expected):
                raise ValueError("Expected a lowercase SHA-256 digest.")
            filename = self.headers.get("X-GGUF-Name")
            name = hub.upload_identity(unquote(filename, errors="strict")) if filename else None
            self.control.new_job("upload", ident, size)
            try:
                self.control.upload(ident, self.rfile, size, expected, name)
            except (OSError, ValueError, RuntimeError) as error:
                self.control.finish(error)
                raise
            self.control.finish()
            return self.json(201, {"id": ident})
        except Conflict as error:
            return self.json(409, {"error": str(error)})
        except hub.ImportIssue as error:
            return self.json(409 if error.code == "already_stored" else 400, {"error": str(error), "code": error.code})
        except (OSError, ValueError, RuntimeError) as error:
            return self.json(400, {"error": str(error)})

    def proxy_chat(self, body):
        if self.control.switching or not self.control.request.acquire(blocking=False):
            return self.json(429, {"error": {"message": "Model busy. Retry shortly."}})
        try:
            if self.control.switching:
                return self.json(429, {"error": {"message": "Model switch in progress."}})
            active = self.control.current()
            if not active or active["id"] != body.get("model"):
                return self.json(404, {"error": {"message": "This model ID is not active."}})
            if body.get("n", 1) != 1:
                return self.json(400, {"error": {"message": "This profile provides one inference slot."}})
            tokens = body.get("max_completion_tokens") or body.get("max_tokens")
            if tokens is not None and (type(tokens) is not int or tokens < 1):
                return self.json(400, {"error": {"message": "Expected a positive output token limit."}})
            body.pop("max_completion_tokens", None)
            body["max_tokens"] = min(tokens or 1024, active["context"] // 2)
            try:
                source = self.control.engine_json("/v1/chat/completions", body, timeout=420)
            except HTTPError as error:
                return self.json(error.code, {"error": {"message": "llama.cpp rejected the request."}})
            except OSError:
                return self.json(502, {"error": {"message": "The model engine is unreachable or timed out."}})
            with source:
                self.headers_for(source.status, source.headers.get("Content-Type", "application/json"))
                try:
                    while chunk := source.read1(65536):
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except (OSError, BrokenPipeError, ConnectionResetError):
                    return
        finally:
            self.control.request.release()

    def do_POST(self):
        admin = self.path.startswith("/manage/")
        if not self.authorized(admin=admin):
            return self.json(403, {"error": {"message": "Valid access key required."}})
        try:
            body = self.object_body()
            if self.path == "/v1/chat/completions":
                return self.proxy_chat(body)
            if self.path == "/manage/measure":
                try:
                    return self.json(200, self.control.measure(body.get("workload")))
                except (OSError, KeyError, IndexError, TypeError):
                    return self.json(502, {"error": "The engine did not complete the measurement."})
            if self.path == "/manage/import/inspect":
                return self.json(200, self.control.preview(body))
            if self.path == "/manage/download":
                ident = model_id(body.get("id"))
                if ident not in self.control.catalog:
                    raise ValueError("Choose a model from the pinned catalog.")
                self.control.new_job("download", ident, self.control.catalog[ident]["bytes"])
                self.control.background(self.control.download, ident)
            elif self.path == "/manage/import/hub":
                url = body.get("url")
                _, revision, file, _ = hub.parse_link(url)
                if not hub.COMMIT.fullmatch(revision) or not file:
                    raise hub.ImportIssue("hub_changed", "Check the link first and select a model variant.")
                ident = model_id(body.get("id"))
                self.control.new_job("import", ident)
                self.control.background(self.control.download_link, url, ident)
            elif self.path == "/manage/activate":
                item = self.control.installed(body.get("id"))
                context = model_context(body.get("context", 8192))
                max_threads = len(os.sched_getaffinity(0))
                threads = body.get("threads", max_threads)
                prompt_threads = body.get("prompt_threads", threads)
                repack_preference = body.get("repack", "auto")
                decoding = body.get("decoding", "standard")
                kv_cache = body.get("kv_cache", "f16")
                if any(type(value) is not int or not 1 <= value <= max_threads
                       for value in (threads, prompt_threads)):
                    raise ValueError("Choose thread counts within the guest CPU quota.")
                if (repack_preference not in ("auto", "off") or decoding not in ("standard", "ngram")
                        or kv_cache not in ("f16", "q8_0")):
                    raise ValueError("Choose a supported CPU performance profile.")
                self.control.new_job("activate", item["id"])
                performance = {"threads": threads, "prompt_threads": prompt_threads,
                               "repack": repack_preference, "decoding": decoding, "kv_cache": kv_cache}
                self.control.background(self.control.activate, item, context, performance)
            elif self.path == "/manage/stop":
                self.control.new_job("stop", "")
                self.control.background(self.control.stop)
            else:
                return self.json(404, {"error": "Unknown route."})
            return self.json(202, {"accepted": True})
        except Conflict as error:
            return self.json(409, {"error": str(error)})
        except hub.ImportIssue as error:
            return self.json(400, {"error": str(error), "code": error.code})
        except subprocess.SubprocessError:
            return self.json(503, {"error": "Cannot check the guest engine budget yet.", "code": "memory_unavailable"})
        except (OSError, ValueError) as error:
            return self.json(400, {"error": str(error)})


def engine_arguments(binary, cfg):
    args = [str(binary), "-m", cfg["file"], "-c", str(cfg["context"]), "-t", str(cfg["threads"]),
            "-tb", str(cfg.get("prompt_threads", cfg["threads"])), "-np", "1", "-ngl", "0",
            "--host", "127.0.0.1", "--port", "18081",
            "--alias", model_id(cfg["id"]), "--no-webui", "--api-key-file", str(DATA / "engine.key"),
            "--load-mode", "mmap", "--lazy-mode", "off"]
    if not cfg["repack"]:
        args.append("--no-repack")
    if cfg.get("decoding") == "ngram":
        args += ["--spec-type", "ngram-simple", "--spec-ngram-simple-size-n", "4",
                 "--spec-ngram-simple-size-m", "12"]
    if cfg.get("kv_cache") == "q8_0":
        args += ["--flash-attn", "on", "--cache-type-k", "q8_0", "--cache-type-v", "q8_0"]
    return args


def run_engine():
    cfg = read_json(DATA / "launch.json")
    binary = HERE / "engine" / "llama-server"
    os.execve(binary, engine_arguments(binary, cfg), {**os.environ, "LD_LIBRARY_PATH": str(binary.parent)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("serve", "engine"))
    args = parser.parse_args()
    if args.action == "engine":
        run_engine()
    with Server(Controller(DATA)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
