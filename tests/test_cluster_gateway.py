"""Exercise the limited cluster gateway against two real loopback HTTP peers."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from model_server.cluster_gateway import Gateway, Replica, RoutingPool


class WorkerHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        authorization=self.headers.get("Authorization")
        self.server.calls.append((body["model"],authorization))
        if authorization!="Bearer worker-"+self.server.name:
            self.send_error(401)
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
        gateway=self.start(Gateway(self.pool,"client-key"))
        self.address=f"http://127.0.0.1:{gateway.server_port}"

    def query(self,route,body=None,*,token="client-key"):
        head={"Authorization":"Bearer "+token}
        data=None
        if body is not None:
            data=json.dumps(body).encode()
            head["Content-Type"]="application/json"
        with urlopen(Request(self.address+route,data=data,headers=head),timeout=5) as response:
            return response.read()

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
