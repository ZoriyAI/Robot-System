from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Event
import time
from unittest import TestCase
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from robot_runtime import Rejected
from robot_tasks import TaskCapacity, TaskConflict, TaskQueue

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

    def request(self, url, path, body=None, authorized=True, method=None):
        headers = {"Content-Type": "application/json"}
        if authorized:
            headers["Authorization"] = "Bearer " + "t" * 32
        query = Request(url + path, data=json.dumps(body).encode() if body is not None else None,
                        headers=headers, method=method)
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
                task["snapshot_id"] = self.request(url, "/v1/devices")[1]["snapshot_id"]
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
                fresh = self.request(url, "/v1/devices")[1]["snapshot_id"]
                self.assertEqual(self.request(url, "/v1/tasks", {**task, "snapshot_id": fresh}), (202, stored))
                cancel = f"/v1/tasks/{TASK_ID}/cancel"
                self.assertEqual(self.request(url, cancel, authorized=False, method="POST")[0], 401)
                self.assertEqual(self.request(url, cancel, method="POST"), (200, stored))
                wrong = {**task, "arguments": {"mode": "320x240"}}
                self.assertEqual(self.request(url, "/v1/tasks", wrong)[0], 409)
            finally:
                self.stop_server(original)
            incomplete = "c0f05811-d490-4859-8554-f48f4bec695b"
            with sqlite3.connect(database, autocommit=True) as connection:
                command = {key: value for key, value in task.items() if key != "request_id"}
                connection.execute("INSERT INTO tasks VALUES (?, ?, 'running', 'then','then',NULL)",
                                   (incomplete, json.dumps(command)))
            restarted, url = self.start_server(database)
            try:
                self.assertEqual(self.request(url, f"/v1/tasks/{TASK_ID}"), (200, stored))
                self.assertEqual(self.request(url, f"/v1/tasks/{incomplete}")[1]["status"], "interrupted")
                lease = self.request(url, "/v1/devices")[1]["snapshot_id"]
                route = "/v1/devices/camera/actions/camera.status"
                self.assertEqual(self.request(url, route, {"arguments": {}, "generation": 1, "snapshot_id": lease}),
                                 (200, {"result": {"mode": "320x240"}}))
                retry = f"/v1/tasks/{incomplete}/retry"
                self.assertEqual(self.request(url, retry, authorized=False, method="POST")[0], 401)
                self.assertEqual(self.request(url, retry, body={}, method="POST")[0], 400)
                with ThreadPoolExecutor(max_workers=6) as clients:
                    results = list(clients.map(lambda _: self.request(url, retry, method="POST"), range(6)))
                self.assertTrue(all(code == 202 for code, _ in results))
                attempt, = {item["id"] for _, item in results}
                self.assertNotEqual(attempt, incomplete)
                for _ in range(50):
                    _, retried = self.request(url, f"/v1/tasks/{attempt}")
                    if retried["status"] == "succeeded":
                        break
                    time.sleep(.03)
                self.assertEqual(retried["retry_of"], incomplete)
                self.assertEqual(retried["response"], stored["response"])
                _, previous = self.request(url, f"/v1/tasks/{incomplete}")
                self.assertEqual(previous["status"], "interrupted")
                self.assertEqual(previous["response"], {"error": "runtime_restarted_before_result"})
                self.assertEqual(previous["retry"], {"available": False, "attempt_id": attempt})
                _, listing = self.request(url, "/v1/tasks")
                self.assertEqual({row["id"] for row in listing["tasks"]}, {TASK_ID, incomplete, attempt})
                self.assertTrue(all("snapshot_id" not in row["command"] for row in listing["tasks"]))
                stale_id = str(uuid4())
                body = {**task, "request_id": stale_id, "generation": 2, "snapshot_id": lease}
                self.assertEqual(self.request(url, "/v1/tasks", body)[0], 202)
                for _ in range(50):
                    _, stale = self.request(url, f"/v1/tasks/{stale_id}")
                    if stale["status"] == "failed":
                        break
                    time.sleep(.03)
                self.assertEqual(stale["response"]["error"], "stale_generation")
                self.assertEqual(self.request(url, f"/v1/tasks/{stale_id}/retry", method="POST"),
                                 (409, {"error": "task_device_changed"}))
            finally:
                self.stop_server(restarted)
            recovered, url = self.start_server(database)
            try:
                self.assertEqual(self.request(url, retry, method="POST"), (202, retried))
                lease = self.request(url, "/v1/devices")[1]["snapshot_id"]
                self.assertEqual(self.request(url, route, {"arguments": {}, "generation": 1, "snapshot_id": lease}),
                                 (200, {"result": {"mode": "320x240"}}))
            finally:
                self.stop_server(recovered)

    def test_cancel_running_and_accepted_tasks_and_preserve_ids(self):
        entered, release = Event(), Event()

        def slow(command, control):
            entered.set()
            if not release.wait(4):
                raise RuntimeError("test did not release worker")
            control.checkpoint()
            return {"mode": "untouched"}

        with tempfile.TemporaryDirectory() as directory:
            with TaskQueue(Path(directory) / "tasks.sqlite", slow, Rejected, limit=3) as queue:
                running = self.submit(queue)
                self.assertTrue(entered.wait(2))
                accepted = self.submit(queue)
                stop = self.submit(queue, operation="drive.emergency_stop")
                with self.assertRaisesRegex(TaskConflict, "cannot_be_cancelled"):
                    queue.cancel(stop["id"])
                with self.assertRaises(TaskCapacity):
                    self.submit(queue)
                self.assertEqual(queue.cancel(accepted["id"])["status"], "cancelled")
                self.assertEqual(queue.cancel(running["id"])["status"], "cancelling")
                release.set()
                outcome = self.wait_task(queue, running["id"])
                self.assertEqual(outcome["status"], "cancelled")
                self.assertEqual(queue.cancel(running["id"]), outcome)
                self.assertEqual(self.wait_task(queue, stop["id"])["status"], "succeeded")

    def test_timeout_before_commit_does_not_apply_side_effect(self):
        clock = [0]
        changes = []

        def slow(command, control):
            clock[0] = 2
            control.checkpoint(commit=True)
            changes.append(command)
            return {}

        with tempfile.TemporaryDirectory() as directory:
            with TaskQueue(Path(directory) / "tasks.sqlite", slow, Rejected, clock=lambda: clock[0], timeout=1) as queue:
                item = self.wait_task(queue, self.submit(queue)["id"])
                self.assertEqual(item["status"], "failed")
                self.assertEqual(item["response"], {"error": "adapter_timeout"})
                self.assertEqual(changes, [])

    def submit(self, queue, operation="camera.status"):
        return queue.submit({"request_id": str(uuid4()), "snapshot_id": str(uuid4()), "device_id": "camera",
                             "operation": operation, "generation": 1, "arguments": {}})

    def wait_task(self, queue, task_id):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            item = queue.get(task_id)
            if item["status"] not in {"accepted", "running", "cancelling"}:
                return item
            time.sleep(.02)
        self.fail("task failed to reach a terminal state")
