"""Lifecycle of the single memory-capped CPU engine."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from urllib.request import Request, urlopen

if __package__:
    from .acceleration import nvidia_devices, select_backend
    from .bench import select_repack
    from .capacity import MAX_CONTEXT, MIN_CONTEXT, memory_estimate, memory_profile
    from .common import DATA, GIB, HERE, Conflict, atomic_json, model_id, read_json
else:
    from acceleration import nvidia_devices, select_backend
    from bench import select_repack
    from capacity import MAX_CONTEXT, MIN_CONTEXT, memory_estimate, memory_profile
    from common import DATA, GIB, HERE, Conflict, atomic_json, model_id, read_json

UNIT = "robot-model-engine.service"
ENGINE = "http://127.0.0.1:18081"
ENGINE_ERRORS = (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError)
CGROUP_ROOT = Path("/sys/fs/cgroup")


def read_cgroup_memory(directory):
    result = {"limit_unbounded": None}
    for key, name in (("current_bytes", "memory.current"), ("peak_bytes", "memory.peak"),
                      ("limit_bytes", "memory.max"), ("swap_bytes", "memory.swap.current")):
        try:
            value = (directory / name).read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            value = ""
        numeric = value.isdecimal()
        result[key] = int(value) if numeric else None
        if key == "limit_bytes" and (numeric or value == "max"):
            result["limit_unbounded"] = value == "max"
    return result


class ActivationFailure(RuntimeError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def memory():
    names = {"MemTotal", "MemAvailable"}
    return {key: int(value.split()[0]) * 1024
            for key, _, value in (row.partition(":") for row in Path("/proc/meminfo").read_text().splitlines())
            if key in names}


def memory_budget(cap, available):
    return max(0, min(cap, available - 2 * GIB))


def choose_memory(weight_bytes, context, cap, available, *, layout=None, cache_type="f16"):
    base = memory_estimate(weight_bytes, context, layout, cache_type)
    ceiling = memory_budget(cap, available)
    if base > ceiling:
        raise ValueError(f"Model and context need an estimated {base / GIB:.1f} GiB. "
                         f"Current engine budget is {max(0, ceiling) / GIB:.1f} GiB.")
    return base + weight_bytes <= ceiling


def model_context(value):
    if type(value) is not int or not MIN_CONTEXT <= value <= MAX_CONTEXT:
        raise ValueError(f"Choose a context between {MIN_CONTEXT} and {MAX_CONTEXT} tokens.")
    return value


def same_activation(active, model, context, performance):
    if not active or active.get("id") != model["id"] or active.get("context") != context:
        return False
    return all(active.get("repack_preference" if name == "repack" else name) == value
               for name, value in performance.items())


class Engine:
    def __init__(self, data, library, update, *, lookup_model=None):
        self.data = data
        self.lib = library
        self.update = update
        self.lookup_model = lookup_model
        self.engine_key = (data / "engine.key").read_text().strip()
        self.request = threading.Lock()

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

    def engine_cap(self, stats):
        limit = self.show_unit("EffectiveMemoryMax")
        return int(limit) if limit.isdecimal() else stats["MemTotal"] * 85 // 100

    def usage(self):
        try:
            group = self.show_unit("ControlGroup")
            if not group.startswith("/") or group == "/":
                return None
            directory = (CGROUP_ROOT / group.lstrip("/")).resolve()
        except (OSError, RuntimeError, subprocess.SubprocessError):
            return None
        if directory == CGROUP_ROOT or not directory.is_relative_to(CGROUP_ROOT):
            return None
        return read_cgroup_memory(directory)

    def systemd(self, action):
        subprocess.run(["sudo", "-n", "/usr/bin/systemctl", action, UNIT], check=True, timeout=35)

    def show_unit(self, prop):
        return subprocess.check_output(["/usr/bin/systemctl", "show", "--value", f"--property={prop}", UNIT],
                                       text=True, timeout=5).strip()

    def stop_engine(self):
        self.update(phase="stop")
        cgroup = self.show_unit("ControlGroup")
        self.systemd("stop")
        events = CGROUP_ROOT / cgroup.lstrip("/") / "cgroup.events" if cgroup else None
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
        compute_config = HERE / "compute.json"
        compute = read_json(compute_config) if compute_config.is_file() else {"requested": "auto", "runtime": "cpu"}
        required = memory_estimate(model["bytes"], context, model.get("kv_layout"), performance.get("kv_cache", "f16"))
        devices = nvidia_devices() if compute["runtime"] == "cuda" else []
        backend = select_backend(compute["requested"], compute["runtime"], devices, required)
        active["compute"] = {"requested": compute["requested"], **backend}
        if model.get("kv_layout"):
            active["memory_plan"] = memory_profile(model["bytes"], context, model["kv_layout"],
                                                   performance.get("kv_cache", "f16"))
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
        previous = self.current()
        if same_activation(previous, model, context, performance):
            self.update(reused=True)
            return
        stats = memory()
        # The unit has an independent cgroup limit. Avoid stopping a running model for an obviously impossible preset.
        limit = self.engine_cap(stats)
        options = {"layout": model.get("kv_layout"), "cache_type": performance.get("kv_cache", "f16")}
        choose_memory(model["bytes"], context, limit, stats["MemTotal"], **options)
        with self.drained():
            self.stop_engine()
            try:
                self.update(phase="memory")
                memory_allows_repack = choose_memory(model["bytes"], context, limit, memory()["MemAvailable"], **options)
                cpu_description = Path("/proc/cpuinfo").read_text()
                repack = select_repack(model, performance["threads"], memory_allows_repack,
                                       performance["repack"], cpu_description, context=context,
                                       prompt_threads=performance.get("prompt_threads", performance["threads"]))
                self.launch(model, context, {**performance, "repack": repack,
                                             "repack_preference": performance["repack"]})
            except ENGINE_ERRORS as error:
                self.stop_engine()
                if not previous:
                    raise
                self.update(recovering=True)
                try:
                    self.restore_previous(previous, limit)
                except ENGINE_ERRORS as recovery_error:
                    self.stop_engine()
                    raise ActivationFailure("activation_restore_failed",
                                            f"Activation failed: {error}. Restoring the previous model failed: {recovery_error}") from recovery_error
                raise ActivationFailure("activation_restored",
                                        f"Activation failed: {error}. The previous model is active again.") from error

    def restore_previous(self, previous, limit):
        ident = model_id(previous["id"])
        model = (self.lookup_model(ident) if self.lookup_model else read_json(self.lib / ident / "manifest.json"))
        if not model or model.get("id") != ident:
            raise ValueError("The previous model is missing from the library.")
        context = previous["context"]
        room_for_repack = choose_memory(model["bytes"], context, limit, memory()["MemAvailable"],
                                        layout=model.get("kv_layout"), cache_type=previous.get("kv_cache", "f16"))
        if previous.get("repack") and not room_for_repack:
            raise ValueError("Free RAM is below the previous model's repack requirements.")
        settings = {name: value for name, value in previous.items() if name not in ("id", "name", "context", "memory_plan")}
        self.launch(model, context, settings)


def engine_arguments(binary, cfg):
    layers = "999" if cfg.get("compute", {}).get("selected") == "cuda" else "0"
    args = [str(binary), "-m", cfg["file"], "-c", str(cfg["context"]), "-t", str(cfg["threads"]),
            "-tb", str(cfg.get("prompt_threads", cfg["threads"])), "-np", "1", "-ngl", layers,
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
    environment = {**os.environ, "LD_LIBRARY_PATH": str(binary.parent)}
    if cfg.get("compute", {}).get("device"):
        environment["CUDA_VISIBLE_DEVICES"] = cfg["compute"]["device"]
    os.execve(binary, engine_arguments(binary, cfg), environment)
