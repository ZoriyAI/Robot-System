"""HTTP and job coordination for the guest's CPU Model Server."""

import argparse
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit

if __package__:
    from . import bench, hub_import as hub
    from .common import CHUNK, DATA, DIGEST, ENGINE_BUILD, HERE, INFERENCE_TIMEOUT, Conflict, model_id
    from .engine import Engine, memory, memory_estimate, model_context, run_engine
    from .history import CAPACITY, History
    from .library import ModelLibrary
    from .traffic import CAPACITY as TRAFFIC_CAPACITY, ResponseMetrics, Traffic
else:
    import bench
    import hub_import as hub
    from common import CHUNK, DATA, DIGEST, ENGINE_BUILD, HERE, INFERENCE_TIMEOUT, Conflict, model_id
    from engine import Engine, memory, memory_estimate, model_context, run_engine
    from history import CAPACITY, History
    from library import ModelLibrary
    from traffic import CAPACITY as TRAFFIC_CAPACITY, ResponseMetrics, Traffic

PORT = 8788
CHAT_WAIT_SECONDS = 12
CHAT_RETRY_SECONDS = 2
MEASUREMENT_FIXTURE_VERSION = 1
CSP = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
ASSETS = {"/": ("dashboard.html", "text/html"), "/dashboard.css": ("dashboard.css", "text/css"),
          "/dashboard.js": ("dashboard.js", "text/javascript")}


class Controller:
    def __init__(self, data):
        self.models = ModelLibrary(data / "models", HERE / "catalog.json", self.update, self.progress)
        self.admin_key = (data / "admin.key").read_text().strip()
        self.client_key = (data / "client.key").read_text().strip()
        self.engine = Engine(data, self.models.lib, self.update, lookup_model=self.models.for_launch)
        self.history = History(data / "measurements.json")
        self.traffic = Traffic()
        self.operation = threading.Lock()
        self.waiting_chat = threading.Lock()
        self.state_lock = threading.Lock()
        self.job = None
        self.switching = False
        self.engine_revision = 0
        try:
            build = (HERE / "engine").resolve(strict=True).name.removeprefix("engine-")
        except (OSError, RuntimeError):
            build = ""
        self.engine_build = build if ENGINE_BUILD.fullmatch(build) else None

    def measurement_scope(self, threads):
        if self.engine_build:
            return {"build": self.engine_build, "vcpus": threads,
                    "fixture_version": MEASUREMENT_FIXTURE_VERSION}
        return None

    def status(self):
        with self.state_lock:
            revision = self.engine_revision
            switching = self.switching
        active = None if switching else self.engine.current()
        usage = (self.engine.usage() or {}) if active else None
        models = self.models.installed_models()
        if usage is not None:
            model = next((item for item in models if item["id"] == active["id"]), None)
            plan = active.get("memory_plan")
            usage["estimate_bytes"] = (plan["estimated"] if plan else
                                       memory_estimate(model["bytes"], active["context"]) if model else None)
            if plan:
                usage["kv_bytes"] = plan["kv_bytes"]
        with self.state_lock:
            switching = switching or self.switching or self.engine_revision != revision
            if switching:
                active = usage = None
            job = self.job.copy() if self.job else None
        threads = len(os.sched_getaffinity(0))
        return {"active": active, "engine_memory": usage, "job": job, "switching": switching,
                "profile_comparison": self.measurement_scope(threads),
                "models": models, "catalog": [{key: row[key] for key in ("id", "name", "bytes")}
                                                       for row in self.models.catalog.values()],
                "memory": memory(), "disk_available": shutil.disk_usage(self.models.lib).free,
                "threads": threads}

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
            if self.switching:
                self.engine_revision += 1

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

    def is_switching(self):
        return self.switching

    def reserve_chat(self):
        if self.switching:
            return 0, "switching"
        if not self.waiting_chat.acquire(blocking=False):
            return 0, "queue_full"
        try:
            if self.engine.request.acquire(blocking=False):
                waited_ms = 0
            else:
                start = time.monotonic()
                acquired = self.engine.request.acquire(timeout=CHAT_WAIT_SECONDS)
                waited_ms = (time.monotonic() - start) * 1000
                if not acquired:
                    return waited_ms, "switching" if self.switching else "wait_timeout"
            if self.switching:
                self.engine.request.release()
                return waited_ms, "switching"
            return waited_ms, None
        finally:
            self.waiting_chat.release()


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

    def headers_for(self, status, content_type, length=None, *, retry_after=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if length is not None:
            self.send_header("Content-Length", str(length))
        if retry_after is not None:
            self.send_header("Retry-After", str(retry_after))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def json(self, status, value, *, retry_after=None):
        body = json.dumps(value, ensure_ascii=False).encode()
        self.headers_for(status, "application/json; charset=utf-8", len(body), retry_after=retry_after)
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
        if path == "/manage/measurements" and self.authorized(admin=True):
            try:
                return self.json(200, {"schema_version": 1, "capacity": CAPACITY,
                                       "records": self.control.history.recent()})
            except (OSError, KeyError, ValueError, TypeError):
                return self.json(503, {"error": "Saved measurements are unavailable.", "code": "history_unavailable"})
        if path == "/manage/traffic":
            if not self.authorized(admin=True):
                return self.json(403, {"error": "Valid dashboard access key required."})
            return self.json(200, {"schema_version": 1, "capacity": TRAFFIC_CAPACITY, "records": self.control.traffic.recent()})
        if path in ("/manage/status", "/manage/connect") and self.authorized(admin=True):
            if path == "/manage/status":
                return self.json(200, self.control.status())
            active = self.control.engine.current() if not self.control.switching else None
            if active:
                return self.json(200, {"active": active, "key": self.control.client_key})
            return self.json(409, {"error": "Activate a model before exporting the connection."})
        if path == "/v1/models" and self.authorized(admin=False):
            active = self.control.engine.current() if not self.control.switching else None
            return self.json(200, {"object": "list", "data": [{"id": active["id"], "object": "model",
                               "owned_by": "robot-system", "context_window": active["context"]}] if active else []})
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
                self.control.models.upload(ident, self.rfile, size, expected, name)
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
        start = time.monotonic()
        stream = body.get("stream") is True
        waited_ms, refusal = self.control.reserve_chat()
        if refusal:
            message = {
                "switching": "Model switch in progress. Retry shortly.",
                "queue_full": "One request is already waiting for the model. Retry shortly.",
                "wait_timeout": "The model did not become available before the wait limit. Retry shortly.",
            }[refusal]
            sample = ResponseMetrics(stream)
            self.control.traffic.append(sample.finish(None, (time.monotonic() - start) * 1000,
                                                      429, refusal, queue_ms=waited_ms))
            return self.json(429, {"error": {"message": message, "code": refusal}}, retry_after=CHAT_RETRY_SECONDS)
        sample = context_error = None
        try:
            active = self.control.engine.current()
            if not active or active["id"] != body.get("model"):
                return self.json(404, {"error": {"message": "This model ID is not active."}})
            if body.get("n", 1) != 1:
                return self.json(400, {"error": {"message": "This profile provides one inference slot."}})
            tokens = body.get("max_completion_tokens") or body.get("max_tokens")
            if tokens is not None and (type(tokens) is not int or tokens < 1):
                return self.json(400, {"error": {"message": "Expected a positive output token limit."}})
            body.pop("max_completion_tokens", None)
            body["max_tokens"] = min(tokens or 1024, active["context"] // 2)
            sample = ResponseMetrics(stream)
            outcome, status = "engine_error", 502
            try:
                source = self.control.engine.engine_json("/v1/chat/completions", body, timeout=INFERENCE_TIMEOUT)
            except HTTPError as error:
                status = error.code
                if context_error := bench.read_context_error(error):
                    needed, limit = context_error
                    outcome = "context_length_exceeded"
                    return self.json(400, {"error": {"code": "context_length_exceeded",
                        "message": f"The request has {needed} input tokens and this Node supports {limit}.",
                        "prompt_tokens": needed, "context_tokens": limit}})
                return self.json(error.code, {"error": {"message": "llama.cpp rejected the request."}})
            except OSError:
                return self.json(502, {"error": {"message": "The model engine is unreachable or timed out."}})
            with source:
                media = source.headers.get("Content-Type", "application/json")
                sample.stream = media.partition(";")[0].strip().lower() == "text/event-stream"
                status = source.status
                outcome = "interrupted"
                try:
                    self.headers_for(source.status, media)
                    while chunk := source.read1(65536):
                        self.wfile.write(chunk)
                        self.wfile.flush()
                        sample.feed(chunk, round((time.monotonic() - start) * 1000, 1))
                except (OSError, BrokenPipeError, ConnectionResetError):
                    return
                outcome = "completed"
        finally:
            self.control.engine.request.release()
            if sample:
                row = sample.finish(active, (time.monotonic() - start) * 1000, status, outcome, queue_ms=waited_ms)
                if context_error:
                    row["input_tokens"], row["context"] = context_error
                self.control.traffic.append(row)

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
                    result = bench.measure(self.control.engine, body.get("workload"), self.control.is_switching)
                except bench.BenchmarkContextError as error:
                    return self.json(422, {"error": str(error), "code": "measurement_context",
                                           "prompt_tokens": error.prompt_tokens, "context_tokens": error.context_tokens})
                except (OSError, KeyError, IndexError, TypeError):
                    return self.json(502, {"error": "The engine did not complete the measurement."})
                result["profile_comparison"] = self.control.measurement_scope(len(os.sched_getaffinity(0)))
                try:
                    saved = self.control.history.append(result)
                except (OSError, KeyError, ValueError, TypeError):
                    return self.json(200, {**result, "saved": False})
                return self.json(200, {**saved, "saved": True})
            if self.path == "/manage/import/inspect":
                return self.json(200, self.control.models.preview(body, self.control.engine.engine_cap))
            if self.path == "/manage/download":
                ident = model_id(body.get("id"))
                if ident not in self.control.models.catalog:
                    raise ValueError("Choose a model from the pinned catalog.")
                self.control.new_job("download", ident, self.control.models.catalog[ident]["bytes"])
                self.control.background(self.control.models.download, ident)
            elif self.path == "/manage/import/hub":
                url = body.get("url")
                _, revision, file, _ = hub.parse_link(url)
                if not hub.COMMIT.fullmatch(revision) or not file:
                    raise hub.ImportIssue("hub_changed", "Check the link first and select a model variant.")
                ident = model_id(body.get("id"))
                self.control.new_job("import", ident)
                self.control.background(self.control.models.download_link, url, ident)
            elif self.path == "/manage/activate":
                item = self.control.models.for_launch(body.get("id"))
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
                self.control.background(self.control.engine.activate, item, context, performance)
            elif self.path == "/manage/stop":
                self.control.new_job("stop", "")
                self.control.background(self.control.engine.stop)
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
