import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from unittest import TestCase
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SERVER = """
from pathlib import Path
import sys
from robot_api import serving
from robot_runtime import Camera, Registry, Rejected
from robot_tasks import TaskQueue

registry = Registry()
registry.attach("camera", Camera())
with TaskQueue(Path(sys.argv[1]), registry.invoke, Rejected) as queue:
    with serving(registry, b"t"*32, Rejected, ("127.0.0.1", 0), queue) as port:
        print(port, flush=True)
        sys.stdin.readline()
"""
TASK_ID = "b0f05811-d490-4859-8554-f48f4bec695b"


class DurableTasksTest(TestCase):
    def start_server(self, path):
        process = subprocess.Popen([sys.executable, "-B", "-c", SERVER, str(path)],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.stdin.close)
        port = int(process.stdout.readline())
        return process, f"http://127.0.0.1:{port}"

    def stop_server(self, process):
        process.stdin.write("\n")
        process.stdin.flush()
        try:
            self.assertEqual(process.wait(timeout=8), 0)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=4)
            raise

    def request(self, url, path, body=None, authorized=True):
        headers = {"Content-Type": "application/json"}
        if authorized:
            headers["Authorization"] = "Bearer " + "t" * 32
        query = Request(url + path, data=json.dumps(body).encode() if body is not None else None, headers=headers)
        try:
            response = urlopen(query, timeout=4)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def test_receipt_survives_process_restart_without_replaying_action(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "tasks.sqlite"
            original, url = self.start_server(database)
            task = {"request_id": TASK_ID, "device_id": "camera", "generation": 1,
                    "operation": "camera.set_mode", "arguments": {"mode": "640x480"}}
            try:
                self.assertEqual(self.request(url, "/v1/tasks", task, authorized=False)[0], 401)
                self.assertIn("/v1/tasks", self.request(url, "/openapi.json")[1]["paths"])
                self.assertEqual(self.request(url, "/v1/tasks", task)[0], 202)
                for _ in range(50):
                    status, stored = self.request(url, f"/v1/tasks/{TASK_ID}")
                    self.assertEqual(status, 200)
                    if stored["status"] == "succeeded":
                        break
                    time.sleep(0.03)
                self.assertEqual(stored["response"], {"result": {"mode": "640x480"}})
                self.assertEqual(self.request(url, "/v1/tasks", task), (202, stored))
                wrong = {**task, "arguments": {"mode": "320x240"}}
                self.assertEqual(self.request(url, "/v1/tasks", wrong)[0], 409)
            finally:
                self.stop_server(original)
            incomplete = "c0f05811-d490-4859-8554-f48f4bec695b"
            with sqlite3.connect(database, autocommit=True) as connection:
                connection.execute("INSERT INTO tasks VALUES (?, '{}', 'running', 'then','then',NULL)", (incomplete,))
            restarted, url = self.start_server(database)
            try:
                self.assertEqual(self.request(url, f"/v1/tasks/{TASK_ID}"), (200, stored))
                self.assertEqual(self.request(url, f"/v1/tasks/{incomplete}")[1]["status"], "interrupted")
                self.request(url, "/v1/devices")
                route = "/v1/devices/camera/actions/camera.status"
                self.assertEqual(self.request(url, route, {"arguments": {}, "generation": 1}),
                                 (200, {"result": {"mode": "320x240"}}))
            finally:
                self.stop_server(restarted)
