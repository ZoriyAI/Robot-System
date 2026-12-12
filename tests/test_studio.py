import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import studio
from install import checkpoint_payload
from studio_preflight import inspect_kvm
from studio_jobs import read_training_progress


class StudioTest(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))

    def test_choose_localized_checklist_for_new_disks(self):
        selection = {"kind": "robot-workspace", "checklist_language": "ru"}
        _, command = studio.launch_spec(selection, self.folder)
        self.assertEqual(command[-2:], ["--instructions", str(studio.ROOT / "BOOT_CHECKLIST.ru.md")])
        _, command = studio.launch_spec({**selection, "instructions": "An operator task"}, self.folder)
        self.assertEqual(Path(command[-1]).read_text(), "- [ ] An operator task\n")
        with self.assertRaises(ValueError):
            studio.launch_spec({**selection, "checklist_language": "../arbitrary"}, self.folder)

    def test_console_feedback_keeps_an_uncertain_save_through_refresh(self):
        job = studio.Job.__new__(studio.Job)
        job.kind = "robot-workspace"
        job.collecting = None
        job.feedback = "saved #2"
        job.inspect_line("save uncertain; restart to check disk")
        job.inspect_line("ROBOT_WORKSPACE_BEGIN")
        job.inspect_line("state unavailable")
        job.inspect_line("ROBOT_WORKSPACE_END")
        self.assertEqual(job.feedback, "save uncertain; restart to check disk")
        self.assertEqual(job.snapshot, ["state unavailable"])

    def test_simulator_uses_tcg_only_when_selected(self):
        selection = {"kind": "simulation", "live": True}
        _, command = studio.launch_spec(selection, self.folder)
        self.assertNotIn("--accel", command)
        _, tcg = studio.launch_spec({**selection, "accelerator": "tcg"}, self.folder)
        self.assertEqual(tcg[tcg.index("--accel") + 1], "tcg")
        self.assertIn("--interactive", tcg)
        with self.assertRaisesRegex(ValueError, "KVM"):
            studio.launch_spec({**selection, "accelerator": "unknown"}, self.folder)

    def test_simulator_startup_exposes_only_documented_receipt_fields(self):
        job = studio.Job.__new__(studio.Job)
        job.kind, job.artifacts = "simulation", self.folder
        (self.folder / "startup.json").write_text(json.dumps({
            "schema_version": 1, "accelerator": "tcg", "stage": "guest_ready_pending",
            "serial_tail_markers": ["secret guest line"], "socket_seconds": .1, "unused": "credential",
        }))
        (self.folder / "guest-console.log").write_bytes(b"Linux version 6.8\n")
        progress = job.simulation_startup()
        self.assertEqual(progress["serial_tail_markers"], ["kernel"])
        self.assertEqual(progress["socket_seconds"], .1)
        self.assertNotIn("unused", progress)
        self.assertIsNone(progress["outcome"])

    def test_post_ready_failure_remains_visible_in_startup_report(self):
        job = studio.Job.__new__(studio.Job)
        job.kind, job.artifacts = "simulation", self.folder
        report = self.folder / "startup.json"
        sample = {"schema_version": 1, "accelerator": "tcg", "stage": "ready", "ready_seconds": 134.2,
                  "outcome": "failed", "verification_phase": "check_contract", "failure": "protocol_or_io_error"}
        report.write_text(json.dumps(sample))
        progress = job.simulation_startup()
        for key, value in sample.items():
            self.assertEqual(progress[key], value)
        report.write_text(json.dumps({**sample, "verification_phase": "/private/path"}))
        self.assertIsNone(job.simulation_startup()["verification_phase"])

    def test_training_progress_keeps_complete_timings_and_legacy_checkpoint(self):
        serial = self.folder / "training.log"
        self.assertIsNone(read_training_progress(serial))
        serial.write_bytes(b"ROBOT_LORA_EPOCH epoch=1 steps=6 last_loss=0.125000\r\n"
                           b"ROBOT_LORA_CHECKPOINT step=8\r\n")
        self.assertEqual(read_training_progress(serial), {"epoch": 1, "steps": 6, "loss": 0.125, "checkpoint_step": 8})
        with serial.open("ab") as log:
            log.write(b"ROBOT_LORA_STAGE optimizing\n"
                      b"ROBOT_LORA_PROGRESS steps=9 total=24 tokens=760 elapsed_ms=3400\n"
                      b"ROBOT_LORA_PROGRESS steps=30 total=24 tokens=888 elapsed_ms=4000\n"
                      b"ROBOT_LORA_PROGRESS steps=10 total=24 tokens=900 elapsed_ms=4")
        self.assertEqual(read_training_progress(serial), {"epoch": 1, "steps": 6, "loss": 0.125, "checkpoint_step": 8,
                                                          "phase": "optimizing", "optimizer_steps": 9, "total_steps": 24,
                                                          "input_tokens": 760, "optimizer_elapsed_ms": 3400})
        with serial.open("ab") as log:
            log.write(b"700\nROBOT_LORA_STAGE evaluation\n")
        self.assertEqual(read_training_progress(serial)["optimizer_elapsed_ms"], 4700)
        self.assertEqual(read_training_progress(serial)["phase"], "evaluation")

    def test_training_eta_uses_only_recent_laps_after_the_resume_boundary(self):
        serial = self.folder / "training.log"
        def sample(step, elapsed):
            return f"ROBOT_LORA_PROGRESS steps={step} total=30 tokens={step * 10} elapsed_ms={elapsed}\n"
        prefix = "ROBOT_LORA_STAGE optimizing\n" + "".join(sample(i, i * 1000) for i in range(8))
        resume = "ROBOT_LORA_RESUME step=6\n" + sample(6, 6000)
        warmup = sample(7, 9000) + sample(9, 13000)
        serial.write_text(prefix + resume + warmup, encoding="ascii")
        self.assertNotIn("optimizer_estimate", read_training_progress(serial))
        with serial.open("a", encoding="ascii") as log:
            log.write(sample(9, 13000) + sample(12, 16000))
        self.assertEqual(read_training_progress(serial)["optimizer_estimate"], {
            "earliest_seconds": 18, "latest_seconds": 36, "sample_count": 2, "refresh_seconds": 20,
        })
        with serial.open("a", encoding="ascii") as log:
            log.write("ROBOT_LORA_STAGE evaluation\n")
        self.assertNotIn("optimizer_estimate", read_training_progress(serial))

    def test_training_eta_hides_a_stale_estimate_until_another_step(self):
        job = studio.Job.__new__(studio.Job)
        job.kind = "training"
        job.artifacts = self.folder
        job.optimizer_sample = job.optimizer_observed = None
        job.status = lambda: "running"
        sample = {"optimizer_steps": 4, "optimizer_elapsed_ms": 10000,
                  "optimizer_estimate": {"refresh_seconds": 20}}
        with patch("studio_jobs.read_training_progress", side_effect=lambda path: sample.copy()), \
             patch("studio_jobs.time.monotonic", side_effect=[100, 120, 121, 122]):
            self.assertIn("optimizer_estimate", job.progress())
            self.assertIn("optimizer_estimate", job.progress())
            self.assertTrue(job.progress()["optimizer_estimate_stale"])
            sample["optimizer_steps"] = 5
            self.assertIn("optimizer_estimate", job.progress())

    def test_training_eta_survives_optimizer_phase_marker_leaving_the_log_tail(self):
        serial = self.folder / "training.log"
        progress = "".join(
            f"ROBOT_LORA_PROGRESS steps={step} total=1000 tokens={step * 100} elapsed_ms={step * 1000}\n"
            for step in range(1, 250)
        )
        self.assertGreater(len(progress), 16384)
        serial.write_text("ROBOT_LORA_STAGE optimizing\n" + progress, encoding="ascii")
        status = read_training_progress(serial)
        self.assertEqual(status["phase"], "optimizing")
        self.assertEqual(status["optimizer_estimate"]["earliest_seconds"], 751)
        with serial.open("a", encoding="ascii") as log:
            log.write("ROBOT_LORA_STAGE evaluation\n")
        status = read_training_progress(serial)
        self.assertEqual(status["phase"], "evaluation")
        self.assertNotIn("optimizer_estimate", status)

    def test_checkpoint_probe_accepts_the_path_given_by_studio(self):
        iso = self.folder / "offline.iso"
        iso.touch()
        with patch("install.subprocess.run") as probe:
            probe.return_value.returncode = 0
            probe.return_value.stdout = "'/lora_checkpoint.py'\n"
            self.assertTrue(checkpoint_payload(str(iso)))
            self.assertTrue(checkpoint_payload(iso))
            self.assertIn(f"stdio:{iso}", probe.call_args.args[0])
            self.assertFalse(checkpoint_payload(None))
            self.assertEqual(probe.call_count, 2)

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

    def test_training_packager_accepts_explicit_inputs_and_owns_the_output(self):
        model = self.folder / "qwen2"
        model.mkdir()
        for name in ("config.json", "tokenizer.json", "tokenizer_config.json", "model.safetensors"):
            (model / name).touch()
        train = self.folder / "train.jsonl"
        heldout = self.folder / "heldout.jsonl"
        for source in (train, heldout):
            source.write_text('{"instruction":"One example","response":"Result"}\n')
        data = {"kind": "training-package", "packages": str(self.folder), "model_dir": str(model),
                "revision": "a" * 40, "train_jsonl": str(train), "eval_jsonl": str(heldout),
                "sft_epochs": 4, "max_sequence_length": 256, "output_dir": "/unrelated"}
        kind, command = studio.launch_spec(data, self.folder)
        self.assertEqual(kind, "training-package")
        self.assertIn("training/prepare_lora.py", command)
        self.assertEqual(command[command.index("--output-dir") + 1], str(self.folder / "training-package"))
        self.assertEqual(command[command.index("--eval-jsonl") + 1], str(heldout))
        self.assertEqual(command[command.index("--seed") + 1], "142")
        _, seeded = studio.launch_spec({**data, "seed": 317}, self.folder)
        self.assertEqual(seeded[seeded.index("--seed") + 1], "317")
        for invalid in (True, -1, 2**32):
            with self.assertRaisesRegex(ValueError, "seed"):
                studio.launch_spec({**data, "seed": invalid}, self.folder)
        with self.assertRaisesRegex(ValueError, "revision"):
            studio.launch_spec({**data, "revision": "latest"}, self.folder)

    def test_split_upload_uses_a_fresh_file_and_keeps_partial_input_unpublished(self):
        target = self.folder / "uploads"
        first = studio.store_training_split(io.BytesIO(b'{"fixture": 1}\n'), 15, target)
        second = studio.store_training_split(io.BytesIO(b"x"), 1, target)
        self.assertNotEqual(first.parent, second.parent)
        self.assertEqual(first.read_bytes(), b'{"fixture": 1}\n')
        self.assertEqual(second.read_bytes(), b"x")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            studio.store_training_split(io.BytesIO(b"x"), 2, target)
        self.assertEqual(sorted(target.glob("*/examples.jsonl")), sorted([first, second]))
        for incorrect in (0, -1, True, studio.MAX_SPLIT_BYTES + 1):
            with self.subTest(incorrect=incorrect), self.assertRaisesRegex(ValueError, "size"):
                studio.store_training_split(io.BytesIO(b"x"), incorrect, target)

    def test_client_disconnect_during_status_response_is_normal(self):
        from unittest.mock import Mock
        handler = studio.Handler.__new__(studio.Handler)
        handler.send_response = Mock()
        handler.send_header = Mock()
        handler.end_headers = Mock(side_effect=BrokenPipeError)
        handler.wfile = Mock()
        handler.respond(200, b"{}", "application/json")
        handler.wfile.write.assert_not_called()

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
            "supported": True, "tools": dict.fromkeys((*studio.ROBOT_BUILD, *studio.QEMU_RUN, "xorriso", "gpgv"), True),
            "firmware": True, "kvm": True, "free_disk_bytes": 10**10, "available_bytes": 32 * 1024**3, "cpus": 4,
        }

    def codes(self, kind, **fields):
        return {x["code"] for x in studio.preflight({"kind": kind, **fields}, self.host, recheck=True)["problems"]}

    def test_kvm_reports_missing_denied_and_non_kvm_devices(self):
        self.assertEqual(inspect_kvm(self.folder / "missing"), "missing")
        with patch("studio_preflight.os.open", side_effect=PermissionError):
            self.assertEqual(inspect_kvm(), "permission_denied")
        self.assertEqual(inspect_kvm(Path("/dev/null")), "unavailable")
        self.host.update(kvm=False, kvm_status="permission_denied")
        problem = studio.preflight({"kind": "robot-workspace"}, self.host)["problems"][0]
        self.assertEqual(problem["code"], "kvm")
        self.assertIn("Sign in again", problem["message_en"])
        self.assertIn("войдите заново", problem["message_ru"])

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
        digest = hashlib.sha256(image.read_bytes()).hexdigest()
        sums.write_text(f"{digest}  {image.name}\n")
        self.assertEqual(self.codes("training", **form), {"image_manifest"})
        image.with_name("SHA256SUMS.gpg").write_bytes(b"signature verified in separate test")
        with patch("ubuntu_image.expected_digest", return_value=digest):
            self.assertEqual(self.codes("training", **form), set())
            self.host.update(available_bytes=1, cpus=2, free_disk_bytes=0)
            self.assertEqual(self.codes("training", **form, run=True), {"ram", "cpu", "disk", "payload"})
            image.write_bytes(b"changed image")
            self.assertEqual(self.codes("training", **form), {"disk", "image_checksum"})
