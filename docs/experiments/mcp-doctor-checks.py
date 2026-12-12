"""Run the real MCP doctor against a local, read-only simulator fixture."""

import argparse
from hashlib import file_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from threading import Thread
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output-dir", type=Path, required=True, help="New directory for the receipts")
args = parser.parse_args()
folder = args.output_dir.resolve()
folder.mkdir(mode=0o700, parents=True, exist_ok=False)
source = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(source))
from robot_api import serving
from robot_runtime import Camera, Drive, Registry, Rejected
from robot_tasks import TaskQueue

token = secrets.token_hex(32)
target = folder / "api-token"
bad_token = folder / "unmatched-token"
url = folder / "api-url"
bad_url = folder / "bad-address"
for path, text in ((target,token),(bad_token,secrets.token_hex(32)),(bad_url,"http://localhost:12345")):
    path.touch(mode=0o600,exist_ok=False)
    path.write_text(text+"\n")
python = sys.executable
env = os.environ.copy()
results = {}
def here(action, expected, *, args=None, url_path=url, token_path=target, program=source/"robot_agent.py"):
    command = [python,*list(args or []),"-B",str(program),"mcp","doctor",
               "--api-url-file",str(url_path),"--api-token-file",str(token_path)]
    start=time.monotonic()
    result=subprocess.run(command,env=env,capture_output=True,text=True,timeout=35)
    elapsed=time.monotonic()-start
    assert token not in result.stdout and token not in result.stderr
    (folder/(action+".stderr")).write_text(result.stderr)
    info=json.loads(result.stdout)
    if expected == "ready":
        assert result.returncode==0 and info["status"]=="ready" and info["device_count"]==2,info
        assert info["checks_passed"]==["configuration","dependency","handshake","discovery","simulator"],info
        assert info["mcp"]=="2.3.0" and info["tools"]==["devices","skills","submit_skill","task_status"]
    else:
        assert result.returncode==1 and info["status"]=="failed" and info["stage"]==expected,info
    results[action]={"elapsed_s":round(elapsed,3),"exit":result.returncode,**info}
    print(action, result.returncode, info.get("stage",info["status"]), round(elapsed,3),flush=True)

camera,drive=Camera(),Drive()
registry=Registry()
registry.attach("camera",camera)
registry.attach("drive",drive)
with TaskQueue(folder/"tasks.sqlite", registry.invoke, Rejected) as queue:
    with serving(registry, token.encode(), Rejected, ("127.0.0.1", 0), queue) as port:
        url.write_text(f"http://127.0.0.1:{port}\n")
        before_queue=queue.receipts()
        here("live-discovery-and-device-read","ready")
        here("invalid-address","configuration",url_path=bad_url)
        here("missing-files","configuration",token_path=folder/"missing-token")
        here("missing-dependency","dependency",args=["-I","-S"])
        here("authentication-or-guest-unavailable","simulator",token_path=bad_token)
        other=folder/"discovery-fixture"
        other.mkdir()
        script=(source/"robot_agent.py").read_text()
        script=script.replace("    def skills() -> list[dict]:","    def old_skill_listing() -> list[dict]:")
        (other/"robot_agent.py").write_text(script)
        (other/"robot_tasks.py").write_bytes((source/"robot_tasks.py").read_bytes())
        here("unexpected-tools-from-stdio","discovery",program=other/"robot_agent.py")
        broken = folder / "handshake-fixture"
        broken.mkdir()
        normal = (source/"robot_agent.py").read_text()
        signature = "def serve_mcp(api, folder):"
        assert normal.count(signature) == 1
        (broken/"robot_agent.py").write_text(normal.replace(signature, signature + '\n    raise RuntimeError("Fixture exits before the stdio handshake.")'))
        here("bridge-exits-before-handshake","handshake",program=broken/"robot_agent.py")
        assert queue.receipts()==before_queue==[]
        assert camera.mode=="320x240" and drive.position_m==0 and not drive.stopped

class SlowFixture(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(12)
        self.close_connection=True
with ThreadingHTTPServer(("127.0.0.1",0),SlowFixture) as server:
    url.write_text(f"http://127.0.0.1:{server.server_port}\n")
    thread=Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        here("bounded-device-response-timeout","simulator")
    finally:
        server.shutdown()
        thread.join(5)
assert 7<results["bounded-device-response-timeout"]["elapsed_s"]<25
with (source/"robot_agent.py").open("rb") as fp:
    source_hash=file_digest(fp,"sha256").hexdigest()
receipt={"scope":"Actual pinned MCP stdio client and server plus the production simulator HTTP runtime on loopback. Local process fixture, not a firmware or physical-device check.",
        "source_sha256":source_hash,"cases":results,"queue_unchanged":True,"device_state_unchanged":True,"bearer_not_in_output":True}
(folder/"proof.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+"\n")
