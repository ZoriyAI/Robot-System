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

from service_node.manager import ServiceNode
from service_node.worker import AdapterCleanupError, TaskWorker, load_result, running_group, signal_group, stop_adapter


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
                receipt = self.worker.execute(self.node.load(), ITEM, "fixture", {"title": "Check the result"})
        renew.assert_called_once()
        self.assertEqual(receipt["status"], "awaiting_review")
        self.assertEqual(receipt["result"]["evidence"], ["test result"])
        saved = json.loads((self.node.root / receipt["receipt_path"]).read_text())
        self.assertEqual(saved["task_id"], ITEM)

    def test_finished_adapter_cannot_publish_result_after_losing_claim(self):
        with patch.object(self.worker, "renew", side_effect=ValueError("not held")):
            receipt = self.worker.execute(self.node.load(), ITEM, "fixture", {"title": "Verify fencing"})
        self.assertEqual(receipt["status"], "lease_lost")
        self.assertIsNone(receipt["result"])

    def test_activity_reads_a_valid_receipt_and_skips_an_outside_link(self):
        attempt = "0123456789abcdef01234567"
        with patch.object(self.worker, "renew"):
            receipt = self.worker.execute(self.node.load(), ITEM, attempt, {"title": "One readback"})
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
            receipt = self.worker.execute(self.node.load(), ITEM, attempt, {"title": "Multilingual proof"})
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
