"""Loopback OpenAI gateway for explicitly attached, matching cluster replicas."""

from dataclasses import dataclass, field
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from secrets import compare_digest
from threading import Lock
from time import monotonic

from .common import CHUNK, model_id
from .cluster_plan import digest

MAX_INPUT_BYTES = 2 * CHUNK
SOCKET_TIMEOUT = 45
REPORT_TTL = 30.0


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
        self.lock = Lock()
        self.replicas = {}
        self.last_turn = 0

    def report(self, replica, *, ready=True):
        model_id(replica.node)
        model_id(replica.model)
        digest(replica.revision)
        if type(replica.port) is not int or not 1 <= replica.port <= 65535:
            raise ValueError("A loopback worker port is required.")
        if not isinstance(replica.token,str) or not replica.token or not replica.token.isascii():
            raise ValueError("A separate worker credential is required.")
        if type(ready) is not bool:
            raise ValueError("Worker readiness must be explicit.")
        with self.lock:
            current = self.replicas.get(replica.node)
            if current and current["replica"] != replica and current["active"]:
                raise ValueError("Drain the node before changing its deployment.")
            for entry in self.replicas.values():
                peer = entry["replica"]
                if peer.node != replica.node and peer.model == replica.model and peer.revision != replica.revision:
                    raise ValueError("One public model ID requires identical deployment revisions.")
            if current and current["replica"] == replica:
                current.update(ready=ready, valid_until=self.clock() + REPORT_TTL)
            else:
                self.replicas[replica.node] = {"replica":replica, "ready":ready, "valid_until":self.clock()+REPORT_TTL,
                                               "active":False, "turn":0}

    def routable(self, entry):
        return entry["ready"] and self.clock() < entry["valid_until"]

    def models(self):
        with self.lock:
            return sorted({entry["replica"].model for entry in self.replicas.values() if self.routable(entry)})

    def take(self, name):
        with self.lock:
            ready = [entry for entry in self.replicas.values() if entry["replica"].model == name and self.routable(entry)]
            if not ready:
                return None, "no_ready_replica"
            free = [entry for entry in ready if not entry["active"]]
            if not free:
                return None, "replicas_busy"
            selected = min(free,key=lambda entry:(entry["turn"],entry["replica"].node))
            self.last_turn += 1
            selected.update(active=True,turn=self.last_turn)
            return selected["replica"],None

    def finish(self, replica):
        with self.lock:
            self.replicas[replica.node]["active"] = False


class Gateway(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self,pool,client_token,port=0):
        if not isinstance(client_token,str) or not client_token or not client_token.isascii():
            raise ValueError("A distinct client credential is required.")
        self.pool = pool
        self.key = ("Bearer "+client_token).encode("ascii")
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

    def do_GET(self):
        if not self.authorized():
            return self.reply(401,{"error":{"message":"Gateway credential required."}})
        if self.path!="/v1/models":
            return self.reply(404,{"error":{"message":"Unknown route."}})
        return self.reply(200,{"object":"list","data":[
            {"id":name,"object":"model","owned_by":"robot-system"} for name in self.server.pool.models()]})

    def do_POST(self):
        if not self.authorized():
            return self.reply(401,{"error":{"message":"Gateway credential required."}})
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
        except (ValueError,KeyError,TypeError,RecursionError):
            return self.reply(400,{"error":{"message":"Send bounded JSON with a model ID."}})
        worker,reason=self.server.pool.take(name)
        if worker is None:
            return self.reply(429 if reason=="replicas_busy" else 503,{"error":{"code":reason}},retry=2)
        upstream=HTTPConnection("127.0.0.1",worker.port,timeout=SOCKET_TIMEOUT)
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
                                      {"error":{"code":"worker_rejected"}})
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
