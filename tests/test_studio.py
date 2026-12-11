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

    def test_fake_job_keeps_log_and_exit_status(self):
        job = studio.Job(self.folder, "training", [sys.executable, "-u", "-c", "print('sandbox task'); raise SystemExit(7)"])
        job.reader.join(timeout=4)
        self.assertFalse(job.reader.is_alive())
        self.assertEqual(job.view()["status"], "error")
        self.assertEqual(job.view()["exit_code"], 7)
        self.assertEqual((self.folder / "job.log").read_text(), "sandbox task\n")
