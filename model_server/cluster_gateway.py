"""Loopback OpenAI gateway for explicitly attached, matching cluster replicas."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from secrets import compare_digest, token_hex
import signal
from sqlite3 import Error as DatabaseError
from tempfile import TemporaryDirectory
from threading import Condition, Event, Lock, Thread
from time import monotonic, sleep
from urllib.parse import parse_qs

from .cluster_batch import BatchQueue
from .cluster_capacity import MAX_AGENT_PERMIT_SECONDS, model_capacity
from .cluster_diagnostics import PROBE_STATES, export_report, probe_worker
from .cluster_enrollment import NodePanel, node_location
from .cluster_plan import digest
from .cluster_ssh import ManagedTunnel, SSHWorker, UnixWorkerConnection
from .common import CHUNK, INFERENCE_TIMEOUT, Conflict, model_id

MAX_INPUT_BYTES = 2 * CHUNK
SOCKET_TIMEOUT = 45
REPORT_TTL = 30.0
QUEUE_TIMEOUT = 90
PANEL_ASSETS = {"/cluster/": ("index.html", "text/html"), "/cluster/panel.js": ("panel.js", "text/javascript"),
                "/cluster/panel.css": ("panel.css", "text/css")}


def local_worker(replica, timeout):
    return HTTPConnection("127.0.0.1", replica.port, timeout=timeout)


def rejected_request(response):
    if response.status == 400:
        try:
            error = json.loads(response.read(4096))["error"]
            needed, limit = error["prompt_tokens"], error["context_tokens"]
            if (error["code"] == "context_length_exceeded" and type(needed) is int and type(limit) is int
                    and needed > limit > 0):
                return {"error": {"code": "context_length_exceeded", "prompt_tokens": needed,
                                  "context_tokens": limit,
                                  "message": f"The request has {needed} input tokens. This deployment supports {limit}."}}
        except (ValueError, KeyError, TypeError, OSError, HTTPException):
            pass
    return {"error": {"code": "worker_rejected"}}


@dataclass(frozen=True)
class Replica:
    node: str
    model: str
    revision: str
    port: int
    token: str = field(repr=False)


class RoutingPool:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.lock = Condition()
        self.replicas = {}
        self.waiting = set()
        self.agent_permits = {}
        self.last_turn = 0

    def report(self, replica, *, ready=True, context_window=None, maintenance=False, probe=None, transport="loopback",
               location="unspecified"):
        model_id(replica.node)
        model_id(replica.model)
        digest(replica.revision)
        if type(replica.port) is not int or not 1 <= replica.port <= 65535:
            raise ValueError("A loopback worker port is required.")
        if not isinstance(replica.token,str) or not replica.token or not replica.token.isascii():
            raise ValueError("A separate worker credential is required.")
        if type(ready) is not bool or type(maintenance) is not bool:
            raise ValueError("Worker readiness and maintenance must be booleans.")
        if probe is not None and (probe[0] not in PROBE_STATES or ready != (probe[0] == "ready")):
            raise ValueError("The probe result must agree with worker readiness.")
        with self.lock:
            current = self.replicas.get(replica.node)
            if current and current["replica"] != replica and current["active"]:
                raise ValueError("Drain the node before changing its deployment.")
            for entry in self.replicas.values():
                peer = entry["replica"]
                if peer.node != replica.node and peer.model == replica.model and peer.revision != replica.revision:
                    raise ValueError("One public model ID requires identical deployment revisions.")
            now = self.clock()
            observed = {"ready": ready, "valid_until": now + REPORT_TTL, "context_window": context_window,
                        "probe": (*probe, now) if probe is not None else None, "transport": transport}
            if current and current["replica"] == replica:
                current.update(observed)
            else:
                self.replicas[replica.node] = {"replica": replica, "active": False, "turn": 0,
                                               "maintenance": maintenance, "location": node_location(location), **observed}
            self.lock.notify_all()

    def connected(self, entry):
        return entry["ready"] and self.clock() < entry["valid_until"]

    def routable(self, entry):
        return self.connected(entry) and not entry["maintenance"]

    def set_maintenance(self, node, enabled, allow_outage, persist):
        with self.lock:
            entry = self.replicas.get(node)
            if entry is None:
                raise ValueError("Choose a configured Node.")
            replica = entry["replica"]
            if entry["maintenance"] != enabled:
                other = any(peer["replica"].node != node and peer["replica"].model == replica.model
                            and self.routable(peer) for peer in self.replicas.values())
                if enabled and not allow_outage and not other:
                    raise Conflict("Confirm that this model can be unavailable in Main during maintenance.")
                persist()
                entry["maintenance"] = enabled
                self.lock.notify_all()
            return {"id": node, "maintenance": enabled, "active": entry["active"]}

    def set_location(self, node, location, persist):
        with self.lock:
            entry = self.replicas.get(node)
            if entry is None:
                raise ValueError("Choose a configured Node.")
            if entry["location"] != location:
                if entry["active"]:
                    raise Conflict("Wait for the active request before changing the Node location.")
                persist()
                entry["location"] = location
                self.lock.notify_all()
            return {"id": node, "location": entry["location"]}

    def models(self):
        with self.lock:
            return sorted({entry["replica"].model for entry in self.replicas.values() if self.routable(entry)})

    def capacity(self, name):
        with self.lock:
            entries = self.routable_entries(name)
            return model_capacity(name, len(entries), sum(not entry["active"] for entry in entries),
                                  name in self.waiting)

    def reserve_agent(self, name, duration):
        with self.lock:
            now = self.clock()
            self.agent_permits = {ticket:value for ticket,value in self.agent_permits.items() if now < value[1]}
            ready = self.routable_entries(name)
            if not ready:
                return {"model":name, "state":"unavailable"}
            existing = sum(model == name for model, _ in self.agent_permits.values())
            if name in self.waiting or existing >= len(ready) or all(entry["active"] for entry in ready):
                return {"model":name, "state":"busy"}
            permit = token_hex(16)
            self.agent_permits[permit] = (name, now + duration)
            return {"model":name, "state":"ready", "permit":permit}

    def release_agent(self, permit):
        with self.lock:
            return self.agent_permits.pop(permit, None) is not None

    def status(self):
        with self.lock:
            nodes = []
            now = self.clock()
            for entry in self.replicas.values():
                replica = entry["replica"]
                fresh = now < entry["valid_until"]
                connected = entry["ready"] and fresh
                ready = connected and not entry["maintenance"]
                probe = entry["probe"]
                waiting = replica.model in self.waiting
                reason = self.routing_reason(entry, fresh, waiting)
                nodes.append({"id": replica.node, "model": replica.model, "deployment_revision": replica.revision,
                              "ready": ready, "active": entry["active"],
                              "maintenance": entry["maintenance"], "connected": connected,
                              "context_window": entry["context_window"] if connected else None,
                              "has_waiting_request": waiting, "routing_reason": reason,
                              "transport": entry["transport"], "last_probe_duration_ms": probe[1] if probe else None,
                              "last_probe_age_ms": max(0, round((now - probe[2]) * 1000)) if probe else None,
                              "location": entry["location"]})
            return {"nodes": nodes}

    @staticmethod
    def routing_reason(entry, fresh, waiting):
        if entry["maintenance"]:
            return "maintenance"
        if not fresh:
            return "stale"
        if not entry["ready"]:
            return entry["probe"][0] if entry["probe"] else "checking"
        if entry["active"]:
            return "queued" if waiting else "busy"
        return "ready"

    def routable_entries(self, name):
        return [entry for entry in self.replicas.values() if entry["replica"].model == name and self.routable(entry)]

    def claim(self, name):
        ready = self.routable_entries(name)
        if not ready:
            return None, "no_ready_replica"
        free = [entry for entry in ready if not entry["active"]]
        if not free:
            return None, "replicas_busy"
        selected = min(free, key=lambda entry: (entry["turn"], entry["replica"].node))
        self.last_turn += 1
        selected.update(active=True, turn=self.last_turn)
        return selected["replica"], None

    def take(self, name, *, wait=0):
        with self.lock:
            if name in self.waiting:
                return None, "replicas_busy"
            worker, reason = self.claim(name)
            if reason != "replicas_busy" or wait <= 0:
                return worker, reason
            self.waiting.add(name)
            self.lock.notify_all()
            deadline = monotonic() + wait
            try:
                while (remaining := deadline - monotonic()) > 0:
                    self.lock.wait(remaining)
                    if monotonic() >= deadline:
                        break
                    worker, reason = self.claim(name)
                    if reason != "replicas_busy":
                        return worker, reason
                return None, "replicas_busy"
            finally:
                self.waiting.discard(name)

    def finish(self, replica):
        with self.lock:
            self.replicas[replica.node]["active"] = False
            self.lock.notify_all()

    def take_bot(self, node):
        with self.lock:
            entry = self.replicas[node]
            if not self.routable(entry):
                raise Conflict("The Bot Node is paused or reconnecting. Wait until Main shows it is ready.")
            if entry["active"]:
                raise Conflict("The Bot Node is busy. Retry after its current turn finishes.")
            entry["active"] = True
            return entry["replica"]

    def take_background(self, node, model, placement):
        with self.lock:
            entry = self.replicas.get(node)
            if (entry is None or entry["replica"].model != model or not self.routable(entry)
                    or entry["active"] or model in self.waiting
                    or placement not in {"selected", "local_only"}
                    or (placement == "local_only" and entry["location"] != "local")):
                return None
            entry["active"] = True
            return entry["replica"]


class Gateway(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self,pool,client_token,port=0,*,queue_timeout=QUEUE_TIMEOUT,default_thinking=None,status_token=None,
                 connect=local_worker):
        if not isinstance(client_token,str) or not client_token or not client_token.isascii():
            raise ValueError("A distinct client credential is required.")
        if default_thinking is not None and type(default_thinking) is not bool:
            raise ValueError("Default thinking must be true or false.")
        self.pool = pool
        self.queue_timeout = queue_timeout
        self.default_thinking = default_thinking
        self.connect = connect
        self.panel = None
        self.batch = None
        self.key = ("Bearer "+client_token).encode("ascii")
        self.status_key = ("Bearer " + status_token).encode("ascii") if status_token else None
        super().__init__(("127.0.0.1",port),Handler)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(SOCKET_TIMEOUT)

    def log_message(self,*args):
        pass

    def reply(self,status,data,retry=None):
        body=json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        if retry is not None:
            self.send_header("Retry-After",str(retry))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        text=self.headers.get("Authorization","").encode("latin-1")
        return compare_digest(text,self.server.key)

    def panel_request(self):
        panel = self.server.panel
        allowed_hosts = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if panel is None or host not in allowed_hosts or (origin is not None and origin != f"http://{host}"):
            self.reply(404, {"error": {"message": "Open the Main panel on its loopback address."}})
            return None
        return panel

    def panel_asset(self):
        if self.panel_request() is None:
            return
        name, media = PANEL_ASSETS[self.path]
        body = (Path(__file__).parent / "main_panel" / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", media + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; "
                         "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def panel_api(self):
        panel = self.panel_request()
        if panel is None:
            return
        supplied = self.headers.get("Authorization", "").encode("latin-1")
        if not compare_digest(supplied, panel.operator):
            return self.reply(401, {"error": {"message": "Main operator credential required."}})
        try:
            if self.command == "GET" and self.path == "/manage/nodes":
                return self.reply(200, {**panel.describe(), "background_jobs": self.server.batch is not None})
            if self.command == "GET" and self.path == "/manage/diagnostics":
                return self.reply(200, export_report(self.server.pool.status()))
            if self.path.startswith("/manage/jobs") and self.server.batch is None:
                return self.reply(404, {"error": {"message": "Background jobs are not enabled on Main."}})
            route, _, parameters = self.path.partition("?")
            if self.command == "GET" and route == "/manage/jobs":
                query = parse_qs(parameters, keep_blank_values=True, strict_parsing=True, max_num_fields=1)
                if query.keys() - {"before"}:
                    raise ValueError("Only the job history cursor is supported.")
                return self.reply(200, self.server.batch.list(query.get("before", [None])[0]))
            if self.command == "GET" and self.path.startswith("/manage/jobs/"):
                return self.job_receipt(self.server.batch.get(self.path.removeprefix("/manage/jobs/")))
            if self.command != "POST" or self.headers.get("Transfer-Encoding"):
                return self.reply(400, {"error": {"message": "Expected a bounded JSON request."}})
            length = int(self.headers.get("Content-Length", ""))
            limit = 20_000 if self.path == "/manage/jobs" else 8192
            if not 0 < length <= limit or self.headers.get_content_type() != "application/json":
                raise ValueError("Expected a bounded JSON request.")
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object.")
            if self.path == "/manage/nodes/scan":
                return self.reply(200, panel.scan(body))
            if self.path == "/manage/nodes":
                return self.reply(201, panel.add(body))
            if self.path == "/manage/nodes/chat":
                return self.reply(200, panel.chat(body))
            if self.path == "/manage/nodes/maintenance":
                return self.reply(200, panel.maintenance(body))
            if self.path == "/manage/nodes/location":
                return self.reply(200, panel.update_location(body))
            if self.path == "/manage/jobs":
                return self.reply(202, self.server.batch.submit(body))
            if self.path == "/manage/jobs/cancel":
                return self.job_receipt(self.server.batch.cancel(body.get("id")))
            return self.reply(404, {"error": {"message": "Unknown Main management route."}})
        except Conflict as error:
            return self.reply(409, {"error": {"message": str(error)}})
        except (TypeError, ValueError, KeyError, RecursionError) as error:
            return self.reply(400, {"error": {"message": str(error)}})
        except (OSError, DatabaseError):
            return self.reply(503, {"error": {"message": "Main could not access its private state or the Node."}})

    def job_receipt(self, job):
        if job is None:
            return self.reply(404, {"error": {"message": "Unknown background job."}})
        return self.reply(200, job)

    def panel_handoff(self):
        panel = self.panel_request()
        if panel is None:
            return
        if self.headers.get("Origin") != "http://" + self.headers.get("Host", ""):
            return self.reply(403, {"error": {"message": "main_handoff_invalid"}})
        try:
            length = int(self.headers.get("Content-Length", ""))
            if not 0 < length <= 256 or self.headers.get("Transfer-Encoding") or self.headers.get_content_type() != "application/json":
                raise ValueError("main_handoff_invalid")
            request = json.loads(self.rfile.read(length))
            if not isinstance(request, dict) or request.keys() != {"ticket"}:
                raise ValueError("main_handoff_invalid")
            return self.reply(200, {"operator_key": panel.accept_handoff(request["ticket"])})
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            return self.reply(403, {"error": {"message": "main_handoff_invalid"}})

    def do_GET(self):
        if self.path in PANEL_ASSETS:
            return self.panel_asset()
        if self.path in ("/manage/nodes", "/manage/jobs", "/manage/diagnostics") or self.path.startswith(
                ("/manage/jobs/", "/manage/jobs?")):
            return self.panel_api()
        if self.path == "/manage/cluster-status":
            supplied = self.headers.get("Authorization", "").encode("latin-1")
            if self.server.status_key is None or not compare_digest(supplied, self.server.status_key):
                return self.reply(401, {"error": {"message": "Cluster status credential required."}})
            return self.reply(200, self.server.pool.status())
        if not self.authorized():
            return self.reply(401,{"error":{"message":"Gateway credential required."}})
        if self.path.partition("?")[0] == "/v1/model-capacity":
            return self.model_capacity()
        if self.path!="/v1/models":
            return self.reply(404,{"error":{"message":"Unknown route."}})
        return self.reply(200,{"object":"list","data":[
            {"id":name,"object":"model","owned_by":"robot-system"} for name in self.server.pool.models()]})

    def model_capacity(self):
        try:
            fields = parse_qs(self.path.partition("?")[2], strict_parsing=True, max_num_fields=1)
            if set(fields) != {"model"}:
                raise ValueError
            name = model_id(fields["model"][0])
        except ValueError:
            return self.reply(400, {"error": {"message": "Provide one valid model ID."}})
        return self.reply(200, self.server.pool.capacity(name))

    def agent_permit(self):
        if self.headers.get("Transfer-Encoding") or self.headers.get_content_type() != "application/json":
            return self.reply(400, {"error":{"code":"agent_permit_input"}})
        try:
            size = int(self.headers.get("Content-Length",""))
            if not 1 <= size <= 1024:
                raise ValueError
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError
            body = json.loads(raw)
            if not isinstance(body,dict):
                raise ValueError
            if self.path == "/v1/agent-permit-release":
                if set(body) != {"permit"} or not isinstance(body["permit"],str) or not re.fullmatch(r"[0-9a-f]{32}", body["permit"]):
                    raise ValueError
                return self.reply(200, {"released":self.server.pool.release_agent(body["permit"])})
            if set(body) != {"model","ttl_seconds"}:
                raise ValueError
            name = model_id(body["model"])
            duration = body["ttl_seconds"]
            if type(duration) is not int or not 1 <= duration <= MAX_AGENT_PERMIT_SECONDS:
                raise ValueError
        except (ValueError,TypeError,RecursionError):
            return self.reply(400, {"error":{"code":"agent_permit_input"}})
        except TimeoutError:
            return self.reply(408, {"error":{"code":"agent_permit_input_timeout"}})
        return self.reply(200, self.server.pool.reserve_agent(name,duration))

    def do_POST(self):
        if self.path == "/manage/panel-handoff":
            return self.panel_handoff()
        if self.path in ("/manage/nodes", "/manage/nodes/scan", "/manage/nodes/chat", "/manage/nodes/maintenance",
                         "/manage/nodes/location",
                         "/manage/jobs", "/manage/jobs/cancel"):
            return self.panel_api()
        if not self.authorized():
            return self.reply(401,{"error":{"message":"Gateway credential required."}})
        if self.path in ("/v1/agent-permit", "/v1/agent-permit-release"):
            return self.agent_permit()
        if self.path!="/v1/chat/completions":
            return self.reply(404,{"error":{"message":"Unknown route."}})
        if self.headers.get("Transfer-Encoding") or self.headers.get_content_type()!="application/json":
            return self.reply(400,{"error":{"message":"Send a bounded JSON object."}})
        try:
            length=int(self.headers.get("Content-Length",""))
            if not 0 < length <= MAX_INPUT_BYTES:
                raise ValueError
            body=self.rfile.read(length)
            if len(body) != length:
                raise ValueError
            parsed=json.loads(body)
            name=model_id(parsed["model"])
            if self.server.default_thinking is not None:
                template = parsed.setdefault("chat_template_kwargs", {})
                if isinstance(template, dict) and "enable_thinking" not in template:
                    template["enable_thinking"] = self.server.default_thinking
                    body = json.dumps(parsed).encode()
        except (ValueError,KeyError,TypeError,RecursionError):
            return self.reply(400,{"error":{"message":"Send bounded JSON with a model ID."}})
        except TimeoutError:
            return self.reply(408,{"error":{"message":"Reading the request body timed out."}})
        worker,reason=self.server.pool.take(name,wait=self.server.queue_timeout)
        if worker is None:
            return self.reply(429 if reason=="replicas_busy" else 503,{"error":{"code":reason}},retry=2)
        upstream=self.server.connect(worker, INFERENCE_TIMEOUT)
        try:
            try:
                upstream.request("POST",self.path,body=body,headers={
                    "Content-Type":"application/json", "Authorization":"Bearer "+worker.token,
                })
                response=upstream.getresponse()
            except (OSError,HTTPException):
                return self.reply(502,{"error":{"code":"worker_unreachable"}})
            with response:
                if response.status != 200:
                    return self.reply(response.status if 400 <= response.status <= 599 else 502,
                                      rejected_request(response))
                self.send_response(response.status)
                media=response.getheader("Content-Type","application/json").partition(";")[0].strip()
                if media not in {"text/event-stream","application/json"}:
                    media="application/json"
                self.send_header("Content-Type",media)
                self.send_header("Cache-Control","no-store")
                self.end_headers()
                try:
                    while chunk:=response.read1(65536):
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except (OSError,HTTPException):
                    return
        finally:
            upstream.close()
            self.server.pool.finish(worker)


def worker_ready(replica, connect=local_worker):
    result, context = probe_worker(replica, connect)
    return result == "ready", context


def serve(config, port):
    config = config.resolve(strict=True)

    def token(relative_path):
        return (config.parent / relative_path).read_text(encoding="ascii").strip()

    settings = json.loads(config.read_text(encoding="utf-8"))
    client_key = token(settings["client_key_file"])
    status_key = token(settings["status_key_file"]) if "status_key_file" in settings else None
    panel_options = settings.get("node_panel")
    batch_path = panel_options.get("background_jobs_file") if panel_options is not None else None
    if batch_path is not None and (not isinstance(batch_path, str) or not batch_path):
        raise ValueError("Configure a private SQLite file for background jobs.")
    replicas = [Replica(item["node"], item["model"], item["revision"], item["port"], token(item["key_file"]))
                for item in settings["replicas"]]
    if len(replicas) > 64 or not replicas and panel_options is None:
        raise ValueError("Configure up to 64 workers. An empty Main needs the Node panel enabled.")
    ssh_workers = {item["node"]: SSHWorker.parse(item["ssh"], config.parent)
                   for item in settings["replicas"] if "ssh" in item}
    local_ports = [replica.port for replica in replicas if replica.node not in ssh_workers]
    credentials = {client_key, *(replica.token for replica in replicas)}
    if (len(credentials) != len(replicas) + 1 or len({item.node for item in replicas}) != len(replicas)
            or len(set(local_ports)) != len(local_ports)):
        raise ValueError("Client and worker credentials, node names and local worker ports must be distinct.")
    if status_key is not None and (not status_key or not status_key.isascii() or status_key in credentials):
        raise ValueError("Use a separate read-only cluster status credential.")
    if status_key is None and any(worker.status_port for worker in ssh_workers.values()):
        raise ValueError("A Node status forward requires a separate read-only status credential.")
    operator = token(panel_options["operator_key_file"]) if panel_options is not None else None
    if status_key is not None:
        credentials.add(status_key)
    if operator is not None and (not re.fullmatch(r"[A-Za-z0-9_-]{24,96}", operator) or operator in credentials):
        raise ValueError("Use a distinct Main panel operator credential.")
    pool = RoutingPool()
    for replica, item in zip(replicas, settings["replicas"], strict=True):
        pool.report(replica, ready=False, maintenance=item.get("maintenance", False),
                    transport="ssh" if replica.node in ssh_workers else "loopback",
                    location=item.get("location", "unspecified"))
    stop = Event()
    tunnels = {}
    workers_lock = Lock()

    def connect(replica, timeout):
        tunnel = tunnels.get(replica.node)
        return UnixWorkerConnection(tunnel.path, replica.port, timeout) if tunnel else local_worker(replica, timeout)

    def observe(replica):
        tunnel = tunnels.get(replica.node)
        if tunnel:
            tunnel.refresh()
        started = monotonic()
        result, context = probe_worker(replica, connect)
        duration = round(1000 * (monotonic() - started))
        ready = result == "ready"
        if tunnel and ready:
            tunnel.verified()
        pool.report(replica, ready=ready, context_window=context, probe=(result, duration),
                    transport="ssh" if tunnel else "loopback")

    def refresh():
        with ThreadPoolExecutor(max_workers=16) as probes:
            while not stop.is_set():
                with workers_lock:
                    snapshot = tuple(replicas)
                tuple(probes.map(observe, snapshot))
                stop.wait(3)

    with ExitStack() as cleanup:
        gateway = cleanup.enter_context(Gateway(pool, client_key, port, default_thinking=settings.get("default_thinking"),
                                                status_token=status_key, connect=connect))
        if ssh_workers or panel_options is not None:
            socket_dir = Path(cleanup.enter_context(TemporaryDirectory(prefix="robot-main-ssh-", dir="/tmp")))
            for index, replica in enumerate(replicas):
                worker = ssh_workers.get(replica.node)
                if worker:
                    if worker.status_port == replica.port:
                        raise ValueError("The Node status forward and inference must use separate ports.")
                    tunnel = ManagedTunnel(worker, replica.port, socket_dir / str(index), gateway.server_port)
                    tunnels[replica.node] = tunnel
                    cleanup.callback(tunnel.close)
        if panel_options is not None:
            credentials.add(operator)

            def prepare_candidate(request, worker):
                replica = Replica(request.node, request.model, request.revision, request.worker_port, request.worker_key)
                with TemporaryDirectory(prefix="scan-", dir=socket_dir) as directory:
                    tunnel = ManagedTunnel(worker, request.worker_port, Path(directory) / "worker", gateway.server_port)
                    try:
                        tunnel.refresh()
                        deadline = monotonic() + 16
                        while not stop.is_set() and monotonic() < deadline:
                            if tunnel.path is None or tunnel.process.poll() is not None:
                                break
                            if tunnel.path.exists():
                                ok, context = worker_ready(replica, lambda _, timeout:
                                                           UnixWorkerConnection(tunnel.path, replica.port, timeout))
                                if ok:
                                    return context
                            sleep(0.25)
                    finally:
                        tunnel.close()
                raise ValueError("The Node did not offer the selected model over SSH. Check the identity, model and key.")

            def commit_worker(request, worker, context):
                replica = Replica(request.node, request.model, request.revision, request.worker_port, request.worker_key)
                with workers_lock:
                    tunnel = ManagedTunnel(worker, replica.port, socket_dir / str(len(replicas)), gateway.server_port)
                    tunnels[replica.node] = tunnel
                    cleanup.callback(tunnel.close)
                    replicas.append(replica)
                    pool.report(replica, ready=False, context_window=context, transport="ssh", location=request.location)

            def bot_request(record, key, message):
                with workers_lock:
                    tunnel = tunnels.get(record["node"])
                    path = tunnel.path if tunnel else None
                if path is None:
                    raise Conflict("The Bot Node is reconnecting. Retry when the Node is ready.")
                port = record["ssh"]["assistant_port"]
                peer = UnixWorkerConnection(path.with_suffix(".bot"), port, timeout=300)
                try:
                    peer.request("POST", "/webhook?agent=robot", json.dumps({"message": message}),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
                    with peer.getresponse() as response:
                        raw = response.read(MAX_INPUT_BYTES + 1)
                        if response.status == 429:
                            raise Conflict("The Bot Node is busy. Retry after its current turn finishes.")
                        if response.status != 200 or len(raw) > MAX_INPUT_BYTES:
                            raise ValueError("ZeroClaw could not complete the request. Check the Bot Node gateway.")
                        result = json.loads(raw)
                except (OSError, HTTPException, json.JSONDecodeError) as error:
                    raise Conflict("Main could not finish the Bot Node request. Check its link and model.") from error
                finally:
                    peer.close()
                answer = result.get("response")
                if not isinstance(answer, str) or not answer.strip():
                    raise ValueError("ZeroClaw returned an empty response.")
                return {"node": record["node"], "answer": answer, "model": record["model"]}

            def send_to_bot(record, key, message):
                replica = pool.take_bot(record["node"])
                try:
                    return bot_request(record, key, message)
                finally:
                    pool.finish(replica)

            gateway.panel = NodePanel(config, settings, panel_options, operator, credentials, status_key, pool.status,
                                      prepare_candidate, commit_worker, send_to_bot, pool.set_maintenance, pool.set_location)
            if batch_path:
                gateway.batch = cleanup.enter_context(BatchQueue(config.parent / batch_path, pool, connect,
                                                                  default_thinking=gateway.default_thinking))
        monitor = Thread(target=refresh, name="cluster-readiness", daemon=True)
        monitor.start()
        print(f"Cluster gateway: http://127.0.0.1:{gateway.server_port}/v1", flush=True)
        try:
            gateway.serve_forever()
        finally:
            stop.set()
            monitor.join()


def stop_gateway(_signal, _frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="JSON describing local workers or managed SSH workers")
    parser.add_argument("--port", type=int, default=18790)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a gateway port from 1 through 65535.")
    signal.signal(signal.SIGTERM, stop_gateway)
    try:
        serve(args.config, args.port)
    except KeyboardInterrupt:
        pass
    except (OSError, DatabaseError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"Cluster gateway configuration error: {error}\n")


if __name__ == "__main__":
    main()
