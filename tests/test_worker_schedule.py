"""Verify schedule ownership and recovery against a temporary user configuration."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_node.manager import ServiceNode
from service_node.schedule import WorkerSchedule, render_units


class WorkerScheduleTests(unittest.TestCase):
    def setUp(self):
        storage = TemporaryDirectory()
        self.addCleanup(storage.cleanup)
        self.root = Path(storage.name)
        self.node = ServiceNode(self.root / "service")
        self.project = self.node.initialize(34327)["project"]
        self.manager = WorkerSchedule(self.node, self.root / "units")
        self.adapter = self.root / "configured 100% adapter"
        self.adapter.touch(mode=0o700)
        self.role = "worker-one"
        self.timer = f"{self.project}-{self.role}.timer"
        self.unit = f"{self.project}-{self.role}.service"
        self.active = False
        self.calls = []
        mocked = patch.object(self.manager, "systemctl", side_effect=self.systemctl)
        self.addCleanup(mocked.stop)
        mocked.start()

    def systemctl(self, action, *args):
        self.calls.append((action, args))
        if action == "show":
            path = self.manager.unit_dir / args[-1]
            return (
                f"LoadState={'loaded' if path.exists() else 'not-found'}\n"
                f"FragmentPath={path if path.exists() else ''}\nDropInPaths=\n"
                f"ActiveState={'active' if self.active else 'inactive'}\n"
                f"UnitFileState={'enabled' if self.active else 'disabled'}\n"
            )
        if action in ("enable", "restart"):
            self.active = True
        if action == "disable":
            self.active = False
        return ""

    def configure(self, interval=60):
        return self.manager.update(self.role, str(self.adapter), interval, 12)

    def test_repeat_pause_resume_and_change_only_the_owned_timer(self):
        self.assertTrue(self.configure()["active"])
        flags = [record for record in self.calls if record[0] in ("enable", "disable", "restart")]
        self.assertEqual(flags, [("enable", ("--now", "--", self.timer))])
        unit = self.manager.unit_dir / self.unit
        before = unit.stat().st_mtime_ns
        self.assertTrue(self.configure()["active"])
        self.assertEqual(unit.stat().st_mtime_ns, before)
        self.assertFalse(self.manager.pause(self.role)["active"])
        self.assertTrue(self.manager.activate(self.role)["active"])
        self.assertEqual(self.configure(300)["settings"]["interval"], 300)
        self.assertIn("OnUnitInactiveSec=300s", (self.manager.unit_dir / self.timer).read_text())
        all_mutations = [args[-1] for action,args in self.calls if action in ("enable","disable","restart")]
        self.assertEqual(set(all_mutations), {self.timer})

    def test_first_install_does_not_overwrite_empty_preexisting_unit(self):
        self.manager.unit_dir.mkdir()
        unit = self.manager.unit_dir / self.unit
        unit.touch()
        with self.assertRaisesRegex(ValueError, "scheduleConflict"):
            self.configure()
        self.assertEqual(unit.read_text(), "")
        self.assertEqual(self.calls, [])

    def test_modified_owned_unit_is_preserved(self):
        self.configure()
        unit = self.manager.unit_dir / self.unit
        original = unit.read_text() + "# local modification\n"
        unit.write_text(original)
        with self.assertRaisesRegex(ValueError, "scheduleConflict"):
            self.configure(120)
        self.assertEqual(unit.read_text(), original)

    def test_partial_install_recovers_on_retry_with_same_profile(self):
        with patch.object(self.manager, "verify_loaded", side_effect=ValueError("Unavailable")):
            with self.assertRaisesRegex(ValueError, "Unavailable"):
                self.configure()
        self.assertTrue(self.manager.status(self.role)["pending"])
        self.assertFalse(self.active)
        self.assertTrue(self.manager.activate(self.role)["active"])
        self.assertFalse(self.manager.status(self.role)["pending"])

    def test_unit_disables_expansion_and_rejects_control_characters(self):
        base = {"root": "/opt/Robot %n", "python": "/usr/bin/python3",
                "runner": '/tmp/100% "$sample" runner', "timeout": 51, "interval": 60}
        units = render_units(self.project, self.root, self.role, base)
        self.assertIn("WorkingDirectory=/opt/Robot %%n", units[self.unit])
        self.assertIn('ExecStart=:"/usr/bin/python3"', units[self.unit])
        self.assertIn(r'"/tmp/100%% \"$sample\" runner"', units[self.unit])
        with self.assertRaisesRegex(ValueError, "schedulePath"):
            render_units(self.project, self.root, self.role, {**base, "runner": "/tmp/setup\nhead"})


if __name__ == "__main__":
    unittest.main()
