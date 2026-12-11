from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

import studio


class StudioTest(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))

    def test_build_only_and_bounded_training_arguments(self):
        kind, command = studio.launch_spec({"kind": "robot-install"}, self.folder)
        self.assertEqual((kind, command[-2:]), ("robot-install", ["install.py", "robot-x"]))
        form = {"kind": "training", "hypervisor": "qemu", "ram": 20, "cpus": 4, "disk": 32}
        self.assertEqual(studio.launch_spec(form, self.folder)[1][-2:], ["--disk-gib", "32"])
        for bad in (True, 0, 2048, "20"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                studio.launch_spec({**form, "ram": bad}, self.folder)
        with self.assertRaisesRegex(ValueError, "prepared LoRA"):
            studio.launch_spec({**form, "run": True}, self.folder)

    def test_paths_and_checklist_validation(self):
        with self.assertRaises(ValueError):
            studio.launch_spec({"kind": "robot-workspace", "session": "../unrelated"}, self.folder)
        with self.assertRaises(ValueError):
            studio.launch_spec({"kind": "robot-install", "instructions": "а" * 60}, self.folder)
        image = self.folder / "sample.iso"
        image.touch()
        _, command = studio.launch_spec({"kind": "robot-import", "image": str(image)}, self.folder)
        self.assertEqual(command[-1], str(image))
        with self.assertRaises(ValueError):
            studio.launch_spec({"kind": "robot-import", "image": str(self.folder)}, self.folder)

    def test_training_progress_phases_steps_and_legacy_logs(self):
        job = studio.Job.__new__(studio.Job)
        job.kind = "training"
        job.artifacts = self.folder
        serial = self.folder / "training-result.log"
        self.assertIsNone(job.progress())
        serial.write_bytes(b"ROBOT_LORA_PHASE load_model\n")
        self.assertEqual(job.progress(), {"phase": "load_model"})
        with serial.open("ab") as stream:
            stream.write(b"ROBOT_LORA_PHASE training\nROBOT_LORA_STEP epoch=1 steps=1 total_steps=32 last_loss=1.250000\n")
            stream.write(b"ROBOT_LORA_EPOCH epoch=1 steps=1 last_loss=1.250000\n")
            stream.write(b"ROBOT_LORA_STEP epoch=1 steps=2 total_steps=32 last_loss=0.")
        self.assertEqual(job.progress(), {"phase": "training", "epoch": 1, "steps": 1,
                                         "total_steps": 32, "loss": 1.25})
        with serial.open("ab") as stream:
            stream.write(b"500000\nROBOT_LORA_STEP epoch=1 steps=3 total_steps=32 last_loss=nan\n")
        self.assertEqual(job.progress(), {"phase": "training", "epoch": 1, "steps": 3,
                                         "total_steps": 32, "loss": None})
        with serial.open("ab") as stream:
            stream.write(b"ROBOT_LORA_PHASE verify_adapter\n")
        self.assertEqual(job.progress(), {"phase": "verify_adapter"})
        serial.write_bytes(b"ROBOT_LORA_EPOCH epoch=2 steps=16 last_loss=0.750000\r\n")
        self.assertEqual(job.progress(), {"epoch": 2, "steps": 16, "loss": 0.75})

    def test_fake_job_keeps_log_and_exit_status(self):
        job = studio.Job(self.folder, "training", [sys.executable, "-u", "-c", "print('sandbox task'); raise SystemExit(7)"])
        job.reader.join(timeout=4)
        self.assertFalse(job.reader.is_alive())
        self.assertEqual(job.view()["status"], "error")
        self.assertEqual(job.view()["exit_code"], 7)
        self.assertEqual((self.folder / "job.log").read_text(), "sandbox task\n")


class CancellationTest(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
    def wait_for(self, condition):
        from time import monotonic, sleep
        deadline = monotonic() + 5
        while monotonic() < deadline:
            if condition():
                return
            sleep(0.025)
        self.fail("The fake process did not reach the expected state")

    def create_job(self, kind, script):
        job = studio.Job(self.folder, kind, [sys.executable, "-u", "-c", script])
        self.addCleanup(self.finalize_job, job)
        return job

    def finalize_job(self, job):
        job.cancel()
        if job.cancel_worker:
            job.cancel_worker.join(timeout=6)
        job.reader.join(timeout=2)

    def test_starting_and_stalled_groups_cancel_and_keep_evidence(self):
        import json
        import signal
        from unittest.mock import patch
        script = """
import os, signal, subprocess, sys, time
for sig in (signal.SIGINT, signal.SIGTERM):
    signal.signal(sig, signal.SIG_IGN)
child=subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
print('worker', child.pid)
time.sleep(30)
"""
        with patch.object(studio.Job, "SHUTDOWN_SIGNALS", ((signal.SIGINT, .1), (signal.SIGTERM, .1), (signal.SIGKILL, 1))):
            job = self.create_job("simulation", script)
            self.wait_for(lambda: "worker" in job.view()["output"])
            self.assertFalse(job.ready)
            self.assertEqual(job.status(), "running")
            job.cancel()
            job.cancel()
            self.assertEqual(job.status(), "cancelling")
            self.wait_for(lambda: job.status() == "cancelled")
        self.assertFalse(job.group_alive())
        receipt = json.loads((self.folder / "job-cancellation.json").read_text())
        self.assertEqual(receipt["signals"], ["SIGINT", "SIGTERM", "SIGKILL"])
        self.assertTrue(receipt["group_stopped"])
        self.assertIn("worker", (self.folder / "job.log").read_text())
        job.cancel("studio_shutdown")
        self.assertEqual(json.loads((self.folder / "job-cancellation.json").read_text()), receipt)

    def test_robot_x_ready_uses_guest_exit(self):
        script = r"""
import sys, time
print("ROBOT_CONSOLE_READY")
print("robot> ", end="", flush=True)
command = b""
while b := sys.stdin.buffer.read(1):
    if b == b"\r":
        if command == b"exit":
            print("\nROBOT_USER_EXIT status=0", flush=True)
            time.sleep(30)
        command = b""
        print("\nrobot> ", end="", flush=True)
    else:
        command += b
"""
        job = self.create_job("robot-workspace", script)
        self.wait_for(lambda: job.view()["guest_ready"])
        job.cancel()
        self.wait_for(lambda: job.status() == "cancelled")
        self.assertTrue(job.view()["guest_exited"])
        self.assertTrue(job.cancellation["guest_exit_requested"])

    def test_busy_robot_x_is_cancellable(self):
        script = r"""
import sys, time
print("ROBOT_CONSOLE_READY")
print("robot> ", end="", flush=True)
sys.stdin.buffer.read(7)
print("\nworking", flush=True)
time.sleep(30)
"""
        job = self.create_job("robot-workspace", script)
        self.wait_for(lambda: "working" in job.view()["output"])
        self.assertTrue(job.busy)
        job.cancel()
        self.wait_for(lambda: job.status() == "cancelled")
        self.assertFalse(job.cancellation["guest_exit_requested"])


class PreflightTest(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.host = {
            "supported": True, "tools": dict.fromkeys((*studio.ROBOT_BUILD, *studio.QEMU_RUN, "xorriso"), True),
            "firmware": True, "kvm": True, "free_disk_bytes": 10**10, "available_bytes": 32 * 1024**3, "cpus": 4,
        }

    def codes(self, kind, **fields):
        return {x["code"] for x in studio.preflight({"kind": kind, **fields}, self.host, recheck=True)["problems"]}

    def test_build_requires_only_build_tools(self):
        self.host["kvm"] = self.host["firmware"] = False
        self.host["tools"].update(dict.fromkeys(studio.QEMU_RUN, False))
        self.assertEqual(self.codes("robot-install"), set())
        self.assertEqual(self.codes("robot-workspace"), {"kvm", "firmware", "tools"})
        for dependency in studio.ROBOT_BUILD:
            with self.subTest(dependency=dependency):
                self.host["tools"][dependency] = False
                self.assertEqual(self.codes("robot-install"), {"tools"})
                self.host["tools"][dependency] = True
        self.host["tools"]["xorriso"] = False
        self.assertEqual(self.codes("robot-iso"), {"tools"})
        self.assertEqual(self.codes("robot-install"), set())

    def test_training_images_resources_and_run_payload(self):
        import hashlib
        image = self.folder / "sample.img"
        form = {"hypervisor": "qemu", "ram": 20, "cpus": 4, "disk": 32, "image": str(image)}
        self.assertEqual(self.codes("training", **form), {"image"})
        image.write_bytes(b"test image")
        self.assertEqual(self.codes("training", **form), {"image_manifest"})
        sums = image.with_name("SHA256SUMS")
        sums.write_text(f"{hashlib.sha256(image.read_bytes()).hexdigest()}  {image.name}\n")
        self.assertEqual(self.codes("training", **form), set())
        self.host.update(available_bytes=1, cpus=2, free_disk_bytes=0)
        self.assertEqual(self.codes("training", **form, run=True), {"ram", "cpu", "disk", "payload"})
        image.write_bytes(b"changed image")
        self.assertEqual(self.codes("training", **form), {"disk", "image_checksum"})
