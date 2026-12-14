from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from model_server.team_roles import DEFAULT_WORKERS, gateway_worker
from service_node.manager import ROLES, ServiceNode
from service_node.shared_attempts import read_attempts, submit_attempt
from service_node.worker import TaskWorker


TASK_ID = "01234567-0123-4321-8123-0123456789ab"
STAMP = "2026-12-14T02:04:05.006000+00:00"
ARGS = {"task_id": TASK_ID, "attempt_id": "5" * 24, "claimed_at": STAMP, "model": "gguf",
        "outcome": "awaiting_review", "elapsed_ms": 3201, "receipt_sha256": "a" * 64}


class SharedAttemptsTest(unittest.TestCase):
    def setUp(self):
        self.queue = Mock()
        self.config = {"project": "robot-service-test"}
        self.queue.load.return_value = self.config
        self.queue.attempt_sharing.return_value = True
        self.slot = {"item": {"id": TASK_ID[:8], "role": "work"},
                     "claimDetail": {"claimedBy": "api:gateway-worker-one", "isExpired": False,
                                     "originalClaimedAt": STAMP}}

    def test_summary_is_attributed_to_lease_and_guarded_on_creation(self):
        self.queue.task_operation.side_effect = [self.slot, {"results": [{"ok": True, "version": 1}]}]
        response = submit_attempt(self.queue, "worker-one", **ARGS)
        read, write = self.queue.task_operation.call_args_list
        self.assertEqual(read.args[1:3], ("gateway-worker-one", "items_read"))
        self.assertEqual(write.args[1:3], ("gateway-worker-one", "notes_write"))
        record = write.args[3]["ops"][0]
        self.assertEqual(record["role"], "work")
        self.assertEqual(record["expectedVersion"], 0)
        self.assertEqual(record["idempotencyKey"], response["receipt_id"])
        stored = json.loads(record["body"])
        self.assertEqual(stored, {**ARGS, "schema": 1, "worker": "worker-one"})

    def test_rejects_other_worker_expired_and_replaced_lease(self):
        for role, flag, when in (("worker-two", False, STAMP), ("worker-one", True, STAMP),
                                 ("worker-one", False, "2026-12-14T02:00:00+00:00")):
            with self.subTest(role=role, flag=flag, when=when):
                self.queue.task_operation.reset_mock()
                self.slot["claimDetail"].update(isExpired=flag, originalClaimedAt=when)
                self.queue.task_operation.return_value = self.slot
                with self.assertRaisesRegex(ValueError, "teamAttemptLease"):
                    submit_attempt(self.queue, role, **ARGS)
                self.queue.task_operation.assert_called_once()

    def test_exact_read_is_scoped_and_rejects_added_payload_fields(self):
        self.queue.task_operation.side_effect = [self.slot, {"results": [{"ok": True, "version": 1}]}]
        reply = submit_attempt(self.queue, "worker-one", **ARGS)
        key = reply["receipt_id"]
        note = self.queue.task_operation.call_args.args[3]["ops"][0]
        row = {"items": [{"key": key, "modifiedAt": STAMP, "version": 1}], "page": {"truncated": False}}
        result = {"key": key, "role": "work", "version": 1, "modifiedAt": STAMP, "body": note["body"]}
        self.queue.task_operation.side_effect = [row, result]
        exact = read_attempts(self.queue, TASK_ID, key, role="worker-two")
        self.assertEqual(exact["attempts"][0]["receipt_sha256"], ARGS["receipt_sha256"])
        reads = self.queue.task_operation.call_args_list[-2:]
        self.assertTrue(all(x.args[1] == "gateway-worker-two" for x in reads))
        self.assertEqual(reads[0].args[3]["keys"], [key])
        result["body"] = json.dumps({**json.loads(note["body"]), "raw_log": "private"})
        self.queue.task_operation.side_effect = [row, result]
        with self.assertRaisesRegex(ValueError, "teamAttemptRead"):
            read_attempts(self.queue, TASK_ID, key)

    def test_two_keys_are_private_and_can_be_added_to_the_stopped_queue(self):
        with TemporaryDirectory() as temporary:
            node = ServiceNode(Path(temporary) / "queue")
            config = node.initialize(41318)
            original_keys = {role: node.read_key(role) for role in ROLES}
            node.compose = Mock(return_value="currently-running")
            with self.assertRaisesRegex(ValueError, "teamAttemptsStopQueue"):
                node.enable_attempt_sharing()
            self.assertFalse(node.attempt_sharing(config))
            node.compose.return_value = ""
            self.assertTrue(node.enable_attempt_sharing()["attempt_sharing"])
            self.assertTrue(node.attempt_sharing(node.initialize(41318)))
            self.assertEqual({role: node.read_key(role) for role in ROLES}, original_keys)
            for role in map(gateway_worker, DEFAULT_WORKERS):
                with self.assertRaisesRegex(ValueError, "serviceNodeRole"):
                    node.connection(role)
                self.assertEqual((node.root / (role + ".key")).stat().st_mode & 0o777, 0o600)

    def test_worker_saves_private_receipt_before_publication_and_releases_after_a_failure(self):
        with TemporaryDirectory() as temporary:
            base = Path(temporary)
            runner = base / "runner"
            runner.touch(mode=0o700)
            self.queue.root = base
            self.queue.load.return_value = {"project": "robot-service-fixture"}
            self.queue.task_operation.side_effect = [
                {"results": [{"ok": True, "claimed": True, "itemId": TASK_ID}]},
                {"id": TASK_ID, "title": "Fixture"},
                {"results": [{"ok": True}]},
                {"results": [{"ok": True, "released": True}]},
            ]
            observed = []

            def publish(_config, _claim, result, path):
                raw = path.read_bytes()
                self.assertEqual(result["task_id"], TASK_ID)
                self.assertEqual(json.loads(raw)["status"], "awaiting_review")
                self.assertEqual(self.queue.task_operation.call_count, 3)
                observed.append(sha256(raw).hexdigest())
                raise ValueError("Queue temporarily unreachable")

            worker = TaskWorker(self.queue, "worker-one", runner, share_attempt=publish)
            worker.run_adapter = Mock(return_value=("awaiting_review", {"summary": "keep private", "evidence": []}))
            result = worker.tick()
            self.assertEqual(result["publication"], {"state": "unconfirmed"})
            self.assertTrue(result["claim_released"])
            stored = base / result["receipt_path"]
            self.assertEqual(sha256(stored.read_bytes()).hexdigest(), observed[0])
            report = ServiceNode(base).recent_attempts()
            self.assertEqual(report[0]["publication"], {"state": "unconfirmed"})
