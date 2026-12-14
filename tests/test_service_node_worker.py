"""Exercise the idle, identity and lease handoff guarantees of a worker tick."""

from pathlib import Path
import json
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import unittest
from unittest.mock import patch

from service_node.manager import QueueUnavailable, ServiceNode
from service_node.worker import AdapterCleanupError, LeaseUnconfirmed, TaskWorker, WorkerLease, load_result, running_group, signal_group, stop_adapter


ITEM = "93a85e9b-1d32-4b99-888f-5966848e92e6"


class TaskWorkerTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.node = ServiceNode(self.root / "team")
        self.node.initialize(34201)
        self.runner = self.root / "runner"
        self.runner.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            "assert 'OPERATOR_SECRET' not in os.environ\n"
            "task=json.load(sys.stdin)\n"
            "print(json.dumps({'task_id':task['task_id'],'summary':'verified','evidence':['test result']}))\n",
            encoding="utf-8",
        )
        self.runner.chmod(0o700)
        self.worker = TaskWorker(self.node, "worker-one", self.runner, run_timeout=5)

    def test_idle_does_not_launch_runner(self):
        with patch.object(self.worker, "advance", return_value={"ok": True, "claimed": False}) as advance:
            with patch.object(self.worker, "execute") as execute:
                answer = self.worker.tick()
        self.assertEqual(answer["status"], "idle")
        self.assertFalse(answer["runner_started"])
        execute.assert_not_called()
        self.assertEqual(advance.call_args.args[1]["select"]["type"], "task")

    def test_real_adapter_returns_validated_result_without_operator_env(self):
        with patch.dict("os.environ", {"OPERATOR_SECRET": "must not reach adapter"}):
            with patch.object(self.worker, "renew") as renew:
                receipt = self.worker.execute(self.node.load(), ITEM, "fixture", {"title": "Check the result"}, WorkerLease(monotonic() + 120))
        renew.assert_called_once()
        self.assertEqual(receipt["status"], "awaiting_review")
        self.assertEqual(receipt["result"]["evidence"], ["test result"])
        saved = json.loads((self.node.root / receipt["receipt_path"]).read_text())
        self.assertEqual(saved["task_id"], ITEM)

    def test_finished_adapter_cannot_publish_result_after_losing_claim(self):
        with patch.object(self.worker, "renew", side_effect=ValueError("not held")):
            receipt = self.worker.execute(self.node.load(), ITEM, "fixture", {"title": "Verify fencing"}, WorkerLease(monotonic() + 120))
        self.assertEqual(receipt["status"], "lease_lost")
        self.assertIsNone(receipt["result"])

    def test_activity_reads_a_valid_receipt_and_skips_an_outside_link(self):
        attempt = "0123456789abcdef01234567"
        with patch.object(self.worker, "renew"):
            receipt = self.worker.execute(self.node.load(), ITEM, attempt, {"title": "One readback"}, WorkerLease(monotonic() + 120))
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "receipt.json").write_text((self.node.root / receipt["receipt_path"]).read_text())
        (self.node.root / "attempts" / ITEM / ("a" * 24)).symlink_to(outside, target_is_directory=True)
        visible = self.node.recent_attempts()
        self.assertEqual(len(visible), 1)
        self.assertEqual(visible[0]["task_id"], ITEM)
        self.assertEqual(visible[0]["status"], "awaiting_review")
        self.assertNotIn("stdout", visible[0])

    def test_result_for_another_task_is_rejected(self):
        out = self.root / "output"
        out.write_text('{"task_id":"other","summary":"ok","evidence":[]}')
        self.assertIsNone(load_result(out, ITEM))

    def test_activity_keeps_a_long_multilingual_receipt(self):
        evidence = ["🌒" * 600] * 12
        result = {"summary": "Проверено", "evidence": evidence}
        attempt = "0123456789abcdef01234567"
        with patch.object(self.worker, "run_adapter", return_value=("awaiting_review", result)):
            receipt = self.worker.execute(self.node.load(), ITEM, attempt, {"title": "Multilingual proof"}, WorkerLease(monotonic() + 120))
        self.assertGreater((self.node.root / receipt["receipt_path"]).stat().st_size, 32768)
        self.assertEqual(self.node.recent_attempts()[0]["result"], result)

    def test_child_in_the_adapter_group_stops_even_after_leader_exit(self):
        code = (
            "import os, pathlib, signal, sys, time\n"
            "ready = pathlib.Path(sys.argv[1])\n"
            "if os.fork() == 0:\n"
            "    signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "    ready.touch()\n"
            "    time.sleep(60)\n"
            "elif sys.argv[2] != 'exit':\n"
            "    time.sleep(60)\n"
        )
        for fate in ("wait", "exit"):
            with self.subTest(leader=fate):
                ready = self.root / fate
                process = subprocess.Popen([sys.executable, "-c", code, str(ready), fate], start_new_session=True)
                try:
                    end = monotonic() + 3
                    while not ready.exists() and monotonic() < end:
                        sleep(0.02)
                    self.assertTrue(ready.exists())
                    if fate == "exit":
                        self.assertEqual(process.wait(timeout=3), 0)
                    self.assertTrue(running_group(process.pid))
                    stop_adapter(process, grace=0.1)
                    self.assertFalse(running_group(process.pid))
                finally:
                    signal_group(process.pid, signal.SIGKILL)
                    process.wait(timeout=3)

    def test_only_transient_renewal_error_retries_and_uses_the_confirmed_deadline(self):
        lease = WorkerLease(140)
        with patch("service_node.worker.monotonic", side_effect=[100, 100, 102, 102]):
            with patch.object(self.worker, "advance", side_effect=[QueueUnavailable("temporarily unavailable"), {"claimed": True}]) as advance:
                self.worker.renew(self.node.load(), ITEM, lease)
        self.assertEqual(advance.call_count, 2)
        self.assertEqual([call.kwargs["timeout"] for call in advance.call_args_list], [4, 4])
        self.assertEqual(lease.confirmed_until, 102 + self.worker.lease_seconds)

    def test_explicit_renewal_refusal_tries_once_and_does_not_extend_the_deadline(self):
        lease = WorkerLease(140)
        with patch("service_node.worker.monotonic", return_value=100):
            with patch.object(self.worker, "advance", return_value={"claimed": False}) as advance:
                with self.assertRaisesRegex(ValueError, "no longer owns"):
                    self.worker.renew(self.node.load(), ITEM, lease)
        advance.assert_called_once()
        self.assertEqual(lease.confirmed_until, 140)

    def test_worker_does_not_retry_renewal_inside_shutdown_margin(self):
        lease = WorkerLease(112)
        with patch("service_node.worker.monotonic", side_effect=[100, 100, 104]):
            with patch.object(self.worker, "advance", side_effect=QueueUnavailable("timeout")) as advance:
                with self.assertRaises(LeaseUnconfirmed):
                    self.worker.renew(self.node.load(), ITEM, lease)
        advance.assert_called_once()
        self.assertLess(advance.call_args.kwargs["timeout"], 4)
        self.assertEqual(lease.confirmed_until, 112)

    def test_short_claim_reserves_time_for_renewal_before_shutdown_margin(self):
        worker = TaskWorker(self.node, "worker-one", self.runner, run_timeout=15, lease_seconds=15)
        now = 100.0
        lease = WorkerLease(now + 10.25)

        def wait_once(*, input, timeout):
            nonlocal now
            if input is not None:
                now += timeout
                raise subprocess.TimeoutExpired(str(self.runner), timeout)
            return None, None

        with patch("service_node.worker.monotonic", side_effect=lambda: now), \
                patch("service_node.worker.subprocess.Popen") as popen, \
                patch("service_node.worker.stop_adapter"), \
                patch("service_node.worker.load_result", return_value={"summary": "verified", "evidence": []}), \
                patch.object(worker, "advance", return_value={"claimed": True}) as advance:
            popen.return_value.returncode = 0
            popen.return_value.communicate.side_effect = wait_once
            receipt = worker.execute(self.node.load(), ITEM, "fixture", {"title": "Verify a short lease"}, lease)
        self.assertEqual(receipt["status"], "awaiting_review")
        self.assertEqual(advance.call_count, 2)
        self.assertGreater(advance.call_args_list[0].kwargs["timeout"], 0.1)

    def test_worker_can_renew_after_slow_setup_before_starting_an_adapter(self):
        worker = TaskWorker(self.node, "worker-one", self.runner, lease_seconds=15)
        lease = WorkerLease(108)
        with patch("service_node.worker.monotonic", return_value=100), \
                patch.object(worker, "advance", return_value={"claimed": True}) as advance:
            receipt = worker.execute(self.node.load(), ITEM, "fixture", {"title": "Renew before starting"}, lease)
        self.assertTrue(receipt["runner_started"])
        self.assertEqual(receipt["status"], "awaiting_review")
        self.assertEqual(advance.call_count, 2)

    def test_worker_confirms_ownership_after_adapter_cleanup_uses_its_grace(self):
        worker = TaskWorker(self.node, "worker-one", self.runner, lease_seconds=15)
        now = 100.0
        lease = WorkerLease(now + 12)

        def finish_cleanup(process):
            nonlocal now
            now += 3

        with patch("service_node.worker.monotonic", side_effect=lambda: now), \
                patch("service_node.worker.subprocess.Popen") as popen, \
                patch("service_node.worker.stop_adapter", side_effect=finish_cleanup), \
                patch("service_node.worker.load_result", return_value={"summary": "verified", "evidence": []}), \
                patch.object(worker, "advance", return_value={"claimed": True}) as advance:
            popen.return_value.returncode = 0
            receipt = worker.execute(self.node.load(), ITEM, "fixture", {"title": "Check ownership after cleanup"}, lease)
        self.assertEqual(receipt["status"], "awaiting_review")
        advance.assert_called_once()
        self.assertEqual(receipt["elapsed_s"], 3)

    def test_unconfirmed_lease_preserves_a_distinct_private_attempt(self):
        attempt = "5" * 24
        with patch.object(self.worker, "renew", side_effect=LeaseUnconfirmed("timeout")):
            receipt = self.worker.execute(self.node.load(), ITEM, attempt, {"title": "Verify shutdown"}, WorkerLease(monotonic() + 120))
        self.assertEqual(receipt["status"], "lease_unconfirmed")
        self.assertIsNone(receipt["result"])
        self.assertEqual(self.node.recent_attempts()[0]["status"], "lease_unconfirmed")

    def test_worker_keeps_claim_if_it_cannot_confirm_adapter_shutdown(self):
        with patch.object(self.worker, "advance", return_value={"claimed": True, "itemId": ITEM}):
            with patch.object(self.node, "task_operation", return_value={"id": ITEM, "title": "Review"}):
                with patch.object(self.worker, "execute", side_effect=AdapterCleanupError("still running")):
                    with patch.object(self.worker, "release") as release:
                        with self.assertRaises(AdapterCleanupError):
                            self.worker.tick()
        release.assert_not_called()


if __name__ == "__main__":
    unittest.main()
