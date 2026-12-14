"""Exercise the limited cluster gateway against two real loopback HTTP peers."""

from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from model_server.cluster_gateway import Gateway, Replica, RoutingPool
from model_server.cluster_mcp import MainStatus
from model_server.common import Conflict


class WorkerHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.last_body = body
        authorization=self.headers.get("Authorization")
        self.server.calls.append((body["model"],authorization))
        if authorization!="Bearer worker-"+self.server.name:
            self.send_error(401)
            return
        if body.get("too_long"):
            self.send_response(400)
            self.end_headers()
            self.wfile.write(json.dumps({"error": {"code": "context_length_exceeded",
                                                  "prompt_tokens": 16531, "context_tokens": 8192,
                                                  "message": "private backend response"}}).encode())
            return
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        base={"id":"cluster-fixture","object":"chat.completion.chunk","model":body["model"],"created":1}
        chunks=[{**base,"choices":[{"index":0,"delta":{"role":"assistant","content":self.server.name},
                                   "finish_reason":None}]}]
        if not body.get("short"):
            chunks.extend([{**base,"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]},
                           {**base,"choices":[],"usage":{"prompt_tokens":4,"completion_tokens":1,"total_tokens":5}}])
        for chunk in chunks:
            self.wfile.write(b"data: "+json.dumps(chunk).encode()+b"\n\n")
        if not body.get("short"):
            self.wfile.write(b"data: [DONE]\n\n")


class GatewayTest(unittest.TestCase):
    def start(self,server):
        worker=Thread(target=server.serve_forever,daemon=True)
        worker.start()
        def stop():
            server.shutdown()
            worker.join(5)
            server.server_close()
        self.addCleanup(stop)
        return server

    def setUp(self):
        self.time=10
        self.pool=RoutingPool(lambda:self.time)
        self.peers=[]
        for name in ("alpha","beta"):
            server=ThreadingHTTPServer(("127.0.0.1",0),WorkerHandler)
            server.name=name
            server.calls=[]
            self.peers.append(self.start(server))
            self.pool.report(Replica(name,"cpu-model","a"*64,server.server_port,"worker-"+name))
        self.gateway=self.start(Gateway(self.pool,"client-key",queue_timeout=0))
        self.address=f"http://127.0.0.1:{self.gateway.server_port}"

    def query(self,route,body=None,*,token="client-key"):
        head={"Authorization":"Bearer "+token}
        data=None
        if body is not None:
            data=json.dumps(body).encode()
            head["Content-Type"]="application/json"
        with urlopen(Request(self.address+route,data=data,headers=head),timeout=5) as response:
            return response.read()

    def test_model_permits_match_replica_count_and_expire(self):
        target="/v1/agent-permit"
        payload={"model":"cpu-model","ttl_seconds":20}
        with ThreadPoolExecutor(max_workers=3) as agents:
            results=list(agents.map(lambda _:json.loads(self.query(target,payload)),range(3)))
        permits=[row["permit"] for row in results if row["state"]=="ready"]
        self.assertEqual(len(set(permits)),2)
        self.assertEqual([row["state"] for row in results].count("busy"),1)
        freed=json.loads(self.query("/v1/agent-permit-release",{"permit":permits[0]}))
        self.assertTrue(freed["released"])
        self.assertEqual(json.loads(self.query(target,payload))["state"],"ready")
        self.time += 21
        self.assertEqual(json.loads(self.query(target,payload))["state"],"ready")
        expired=json.loads(self.query("/v1/agent-permit-release",{"permit":permits[1]}))
        self.assertFalse(expired["released"])
        self.assertEqual(json.loads(self.query(target,payload))["state"],"ready")
        self.assertFalse(any(node.calls for node in self.peers))

    def test_permits_wait_for_a_real_model_slot_and_require_the_client_key(self):
        active=[self.pool.take("cpu-model")[0] for _ in self.peers]
        payload={"model":"cpu-model","ttl_seconds":40}
        self.assertEqual(json.loads(self.query("/v1/agent-permit",payload))["state"],"busy")
        self.pool.finish(active[0])
        self.assertEqual(json.loads(self.query("/v1/agent-permit",payload))["state"],"ready")
        self.pool.finish(active[1])
        with self.assertRaises(HTTPError) as denied:
            self.query("/v1/agent-permit",payload,token="wrong")
        self.assertEqual(denied.exception.code,401)
        with self.assertRaises(HTTPError) as rejected:
            self.query("/v1/agent-permit",{"model":"cpu-model","ttl_seconds":True})
        self.assertEqual(rejected.exception.code,400)

    def test_one_catalog_and_alternating_worker_streams(self):
        catalog=json.loads(self.query("/v1/models"))
        self.assertEqual([row["id"] for row in catalog["data"]],["cpu-model"])
        first=self.query("/v1/chat/completions",{"model":"cpu-model","stream":True})
        second=self.query("/v1/chat/completions",{"model":"cpu-model","stream":True})
        self.assertIn(b"alpha",first)
        self.assertIn(b"beta",second)
        self.assertTrue(first.endswith(b"data: [DONE]\n\n") and second.endswith(b"data: [DONE]\n\n"))
        self.assertEqual([node.calls for node in self.peers],
                         [[("cpu-model","Bearer worker-alpha")],[("cpu-model","Bearer worker-beta")]])

    def test_capacity_read_reports_matching_free_and_busy_slots_without_starting_inference(self):
        target = "/v1/model-capacity?model=cpu-model"
        available = json.loads(self.query(target))
        self.assertEqual((available["state"], available["ready_replicas"], available["available_replicas"]),
                         ("ready", 2, 2))
        leases = [self.pool.take("cpu-model")[0] for _ in self.peers]
        busy = json.loads(self.query(target))
        self.assertEqual((busy["state"], busy["available_replicas"]), ("busy", 0))
        self.gateway.status_key = b"Bearer status-test-key"
        main = MainStatus(self.gateway.server_port, "status-test-key")
        self.assertEqual(main.capacity("cpu-model")["state"], "busy")
        self.pool.finish(leases[0])
        self.assertEqual(json.loads(self.query(target))["available_replicas"], 1)
        self.pool.finish(leases[1])
        self.time += 31
        self.assertEqual(json.loads(self.query(target))["state"], "unavailable")
        for route, token, code in ((target, "wrong", 401), (target + "&other=1", "client-key", 400)):
            with self.subTest(route=route), self.assertRaises(HTTPError) as error:
                self.query(route, token=token)
            self.assertEqual(error.exception.code, code)
            error.exception.close()
        self.assertEqual([peer.calls for peer in self.peers], [[], []])

    def test_paused_replica_finishes_its_work_while_other_replica_serves_new_requests(self):
        active = self.pool.take_bot("alpha")
        saved = []
        receipt = self.pool.set_maintenance("alpha", True, False, lambda: saved.append(True))
        self.assertTrue(receipt["active"])
        self.pool.report(active, context_window=8192)
        state = self.pool.status()["nodes"][0]
        self.assertTrue(state["maintenance"] and state["connected"] and state["active"])
        self.assertFalse(state["ready"])
        with self.assertRaisesRegex(Conflict, "paused"):
            self.pool.take_bot("alpha")
        second = self.query("/v1/chat/completions", {"model": "cpu-model", "stream": True})
        self.assertIn(b"beta", second)
        self.assertTrue(second.endswith(b"data: [DONE]\n\n"))
        self.pool.finish(active)
        self.assertFalse(self.pool.status()["nodes"][0]["active"])
        self.pool.set_maintenance("alpha", False, False, lambda: saved.append(False))
        third = self.query("/v1/chat/completions", {"model": "cpu-model", "stream": True})
        self.assertIn(b"alpha", third)
        self.assertEqual(saved, [True, False])

    def test_authenticated_capacity_and_stale_state_are_distinct(self):
        with self.assertRaises(HTTPError) as denied:
            self.query("/v1/models",token="wrong")
        self.assertEqual(denied.exception.code,401)
        denied.exception.close()
        leased=[self.pool.take("cpu-model")[0] for _ in range(2)]
        with self.assertRaises(HTTPError) as busy:
            self.query("/v1/chat/completions",{"model":"cpu-model"})
        self.assertEqual(busy.exception.code,429)
        busy.exception.close()
        for worker in leased:
            self.pool.finish(worker)
        self.time+=30
        self.assertEqual(json.loads(self.query("/v1/models"))["data"],[])
        with self.assertRaises(HTTPError) as stale:
            self.query("/v1/chat/completions",{"model":"cpu-model"})
        self.assertEqual(stale.exception.code,503)
        stale.exception.close()

    def test_a_partial_stream_is_not_replayed_and_mismatched_revisions_are_refused(self):
        result=self.query("/v1/chat/completions",{"model":"cpu-model","short":True})
        self.assertIn(b"alpha",result)
        self.assertNotIn(b"[DONE]",result)
        self.assertEqual(len(self.peers[1].calls),0)
        with self.assertRaisesRegex(ValueError,"identical deployment"):
            self.pool.report(Replica("gamma","cpu-model","b"*64,9000,"worker-key"))

    def test_one_overlapping_client_waits_and_additional_requests_are_bounded(self):
        self.gateway.queue_timeout = 3
        leased = [self.pool.take("cpu-model")[0] for _ in self.peers]
        result = []
        def send_waiting():
            result.append(self.query("/v1/chat/completions", {"model": "cpu-model", "stream": True}))

        waiting = Thread(target=send_waiting)
        waiting.start()
        try:
            with self.pool.lock:
                self.assertTrue(self.pool.lock.wait_for(lambda: "cpu-model" in self.pool.waiting, timeout=2))
            with self.assertRaises(HTTPError) as full:
                self.query("/v1/chat/completions", {"model": "cpu-model"})
            self.assertEqual(full.exception.code, 429)
            full.exception.close()
            self.assertEqual([peer.calls for peer in self.peers], [[], []])
        finally:
            for worker in leased:
                self.pool.finish(worker)
            waiting.join(5)
        self.assertFalse(waiting.is_alive())
        self.assertEqual(len(result), 1)
        self.assertIn(b"data: [DONE]", result[0])

    def test_context_refusal_reports_limits_without_replaying_or_exposing_worker_text(self):
        with self.assertRaises(HTTPError) as rejected:
            self.query("/v1/chat/completions", {"model": "cpu-model", "too_long": True})
        with rejected.exception as reply:
            self.assertEqual(reply.code, 400)
            error = json.load(reply)["error"]
        self.assertEqual((error["code"], error["prompt_tokens"], error["context_tokens"]),
                         ("context_length_exceeded", 16531, 8192))
        self.assertNotIn("private backend response", error["message"])
        self.assertFalse(self.peers[1].calls)

    def test_explicit_thinking_choice_wins_over_the_gateway_default(self):
        self.gateway.default_thinking = False
        self.query("/v1/chat/completions", {"model": "cpu-model"})
        self.assertFalse(self.peers[0].last_body["chat_template_kwargs"]["enable_thinking"])
        self.query("/v1/chat/completions", {"model": "cpu-model",
                                          "chat_template_kwargs": {"enable_thinking": True}})
        self.assertTrue(self.peers[1].last_body["chat_template_kwargs"]["enable_thinking"])

    def test_main_status_uses_separate_credential_and_actual_context_window(self):
        self.gateway.status_key = b"Bearer read-only-status"
        replica = Replica("alpha", "cpu-model", "a" * 64, self.peers[0].server_port, "worker-alpha")
        self.pool.report(replica, context_window=8192)
        with self.assertRaises(HTTPError) as denied:
            self.query("/manage/cluster-status")
        self.assertEqual(401, denied.exception.code)
        denied.exception.close()
        main = MainStatus(self.gateway.server_port, "read-only-status")
        plan = main.context_fit("cpu-model", 8000, 128)
        self.assertEqual(plan["eligible_nodes"], ["alpha"])
        self.assertEqual(main.context_fit("cpu-model", 8192, 1)["ready_windows"],
                         [{"node": "alpha", "context_tokens": 8192}, {"node": "beta", "context_tokens": None}])
        self.assertNotIn("worker-alpha", json.dumps(main.status()))
