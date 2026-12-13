from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import monotonic, sleep
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from model_server.cluster_batch import BatchQueue
from model_server.cluster_gateway import Replica, RoutingPool, local_worker
from model_server.common import INFERENCE_TIMEOUT, Conflict


class Reply(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        self.server.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.server.visited.set()
        if self.server.drop:
            self.close_connection = True
            return
        body = json.dumps({"choices": [{"message": {"content": "15"}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class BatchQueueTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "jobs.sqlite3"
        server = ThreadingHTTPServer(("127.0.0.1", 0), Reply)
        self.addCleanup(server.server_close)
        server.seen = []
        server.visited = Event()
        server.drop = False
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.shutdown)
        self.server = server
        self.pool = RoutingPool()
        self.replica = Replica("demo", "math", "a" * 64, server.server_port, "worker")
        self.pool.report(self.replica, context_window=8192, maintenance=True)
        self.job = {"request_id": str(uuid4()), "node": "demo", "model": "math", "max_tokens": 12, "prompt": "What is 10 + 5?"}

    def wait_for(self, store, status):
        deadline = monotonic() + 5
        while monotonic() < deadline:
            receipt = store.get(self.job["request_id"])
            if receipt["status"] == status:
                return receipt
            sleep(0.035)
        self.fail(f"Task did not enter expected state {status}: {receipt}")

    def test_queued_job_survives_restart_and_equal_requests_are_idempotent(self):
        with BatchQueue(self.path, self.pool, local_worker) as first:
            initial = first.submit(self.job)
            self.assertEqual(first.submit(self.job), initial)
            with self.assertRaises(Conflict):
                first.submit({**self.job, "prompt": "Another prompt."})
            self.assertEqual(initial["status"], "queued")
            self.assertNotIn("prompt", first.list()["jobs"][0])
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

        connect = Mock(wraps=local_worker)
        with BatchQueue(self.path, self.pool, connect, default_thinking=False) as restarted:
            self.assertEqual(restarted.get(initial["id"])["status"], "queued")
            self.pool.set_maintenance("demo", False, False, lambda: None)
            self.assertEqual(self.wait_for(restarted, "completed")["result"]["answer"], "15")
        self.assertEqual(len(self.server.seen), 1)
        self.assertEqual(self.server.seen[0]["chat_template_kwargs"], {"enable_thinking": False})
        connect.assert_called_once_with(self.replica, INFERENCE_TIMEOUT)

    def test_transport_loss_does_not_repeat_the_request(self):
        self.server.drop = True
        with BatchQueue(self.path, self.pool, local_worker) as first:
            initial = first.submit(self.job)
            self.pool.set_maintenance("demo", False, False, lambda: None)
            self.assertEqual(self.wait_for(first, "interrupted")["result"]["reason"], "worker_outcome_unknown")
        with BatchQueue(self.path, self.pool, local_worker) as restarted:
            self.assertEqual(restarted.submit(self.job)["status"], "interrupted")
            self.assertEqual(restarted.get(initial["id"])["status"], "interrupted")
        self.assertEqual(len(self.server.seen), 1)

    def test_restart_records_an_unknown_previous_dispatch_and_cancel_is_for_queued_jobs(self):
        with BatchQueue(self.path, self.pool, local_worker) as first:
            first.submit(self.job)
            second = first.submit({**self.job, "request_id": str(uuid4())})
            first.cancel(second["id"])
            with closing(first.database()) as db, db:
                db.execute("UPDATE batch_jobs SET status='running' WHERE id=?", (self.job["request_id"],))
        with BatchQueue(self.path, self.pool, local_worker) as restarted:
            self.assertEqual(restarted.get(second["id"])["status"], "cancelled")
            self.assertEqual(restarted.get(self.job["request_id"])["result"]["reason"], "main_restarted_before_result")
            with self.assertRaises(Conflict):
                restarted.cancel(self.job["request_id"])

    def test_finished_receipts_remain_and_do_not_consume_queue_slots(self):
        with patch("model_server.cluster_batch.MAX_ACTIVE_JOBS", 1), BatchQueue(self.path, self.pool, local_worker) as queue:
            previous = queue.submit(self.job)
            following = {**self.job, "request_id": str(uuid4())}
            with self.assertRaises(Conflict):
                queue.submit(following)
            queue.cancel(previous["id"])
            self.assertEqual(queue.submit(following)["status"], "queued")
            self.assertEqual(queue.get(previous["id"])["status"], "cancelled")

    def test_older_waiting_jobs_remain_accessible_through_job_history(self):
        with BatchQueue(self.path, self.pool, local_worker) as queue:
            records = [queue.submit({**self.job, "request_id": str(uuid4())}) for _index in range(26)]
            page = queue.list()
            self.assertEqual(len(page["jobs"]), 25)
            self.assertNotIn(records[0]["id"], [job["id"] for job in page["jobs"]])
            older = queue.list(page["next_before"])
            receipt, = older["jobs"]
            self.assertEqual(receipt["id"], records[0]["id"])
            self.assertIsNone(older["next_before"])
            self.assertEqual(queue.cancel(receipt["id"])["status"], "cancelled")

    def test_local_only_blocks_cloud_at_submission_and_after_location_changes(self):
        self.pool.set_location("demo", "cloud", lambda: None)
        private = {**self.job, "placement": "local_only"}
        with BatchQueue(self.path, self.pool, local_worker) as queue:
            with self.assertRaisesRegex(Conflict, "designated local"):
                queue.submit(private)
            self.assertIsNone(queue.get(private["request_id"]))
            self.pool.set_location("demo", "local", lambda: None)
            self.assertEqual(queue.submit(private)["status"], "queued")
            self.pool.set_location("demo", "cloud", lambda: None)
            self.pool.set_maintenance("demo", False, False, lambda: None)
            self.assertIsNone(queue.next_job())
            self.assertTrue(queue.get(private["request_id"])["awaiting_local_node"])
            self.assertFalse(self.server.visited.is_set())
            self.pool.set_location("demo", "local", lambda: None)
            self.assertEqual(self.wait_for(queue, "completed")["result"]["answer"], "15")
        self.assertEqual(len(self.server.seen), 1)

    def test_old_job_receipts_gain_placement_without_losing_history(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE batch_jobs (
                id TEXT PRIMARY KEY, node TEXT NOT NULL, model TEXT NOT NULL,
                prompt TEXT NOT NULL, max_tokens INTEGER NOT NULL, status TEXT NOT NULL,
                created TEXT NOT NULL, updated TEXT NOT NULL, result TEXT
            )""")
            db.execute("INSERT INTO batch_jobs VALUES (?,?,?,?,?,?,?,?,NULL)",
                       (self.job["request_id"], "demo", "math", "Old prompt", 12, "cancelled", "old", "old"))
        self.path.chmod(0o600)
        with BatchQueue(self.path, self.pool, local_worker) as queue:
            old = queue.get(self.job["request_id"])
            self.assertEqual((old["placement"], old["prompt"], old["status"]), ("selected", "Old prompt", "cancelled"))
