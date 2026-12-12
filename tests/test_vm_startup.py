"""Behavioral checks for portable, bounded simulator startup diagnostics."""

import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import Mock, patch

from vm_smoke import exercise_guest, rejection_receipt, startup_serial_markers, write_startup_receipt, STARTUP_TAIL_BYTES


class StartupDiagnosticsTests(unittest.TestCase):
    def test_missing_and_empty_console_are_distinct(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "guest-console.log"
            self.assertIsNone(startup_serial_markers(path))
            path.touch()
            self.assertEqual(startup_serial_markers(path), [])

    def test_receipt_is_bounded_and_contains_only_fixed_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run / "guest-console.log").write_bytes(
                b"Linux version 6.8\n" + b"x" * STARTUP_TAIL_BYTES
                + b"\nCloud-init v. 24.4 running 'modules:final'\n"
                + b"unrelated job finished at 12:00\n"
                + b"token=SECRET-DO-NOT-PUBLISH /home/private/guest\n"
            )
            process = Mock()
            process.poll.return_value = None
            startup = {"schema_version": 1, "accelerator": "tcg", "ubuntu_image_sha256": "a" * 64,
                       "stage": "guest_ready_pending", "socket_seconds": 1.25,
                       "ready_seconds": None, "failure": "timeout",
                       "readiness_timeout_seconds": 240}
            with patch("vm_smoke.time.monotonic", return_value=251.5):
                write_startup_receipt(run, startup, process, started=10)
            raw = (run / "startup.json").read_text()
            receipt = json.loads(raw)
            self.assertEqual(receipt["serial_tail_markers"], ["cloud_init_final"])
            self.assertEqual(receipt["run_elapsed_seconds"], 241.5)
            self.assertIsNone(receipt["qemu_exit_code"])
            self.assertIsNone(receipt["ready_seconds"])
            self.assertNotIn("SECRET", raw)
            self.assertNotIn("/home/private", raw)
            self.assertNotIn(directory, raw)

    def test_readiness_timeout_never_marks_ready(self):
        with tempfile.TemporaryDirectory() as directory:
            # A real socket with an open peer that never responds.
            client, peer = socket.socketpair()
            with client, peer:
                client.settimeout(0.02)
                callback = Mock()
                with self.assertRaisesRegex(RuntimeError, "did not report readiness") as raised:
                    exercise_guest(Path(directory), client, False, Mock(), False,
                                   on_ready=callback)
                self.assertIsInstance(raised.exception.__cause__, TimeoutError)
                callback.assert_not_called()

    def test_ready_milestone_precedes_later_protocol_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            client, peer = socket.socketpair()
            with client, peer:
                client.settimeout(0.2)
                peer.sendall(b'{"event":"ready","boot_id":"fixture-guest","system":"Ubuntu"}\n')
                peer.shutdown(socket.SHUT_WR)
                callback = Mock()
                with self.assertRaisesRegex(RuntimeError, "Missing or incomplete response"):
                    exercise_guest(Path(directory), client, False, Mock(), False,
                                   on_ready=callback)
                callback.assert_called_once()


class RejectionReceiptTests(unittest.TestCase):
    def test_stable_digest_excludes_run_identity_and_tracks_reason(self):
        report = {
            "api": {"invalid_move_status": 400, "stopped_move_status": 409,
                    "camera_removed_status": 404, "stale_generation_status": 409},
            "navigation": {"position_after_stop_m": 0.0, "workspace_limit": {"error": "outside_workspace"}},
            "workspace_limit_status": 409,
            "invalid_move": {"error": "invalid_arguments"},
            "stopped_move": {"error": "emergency_stop_active"},
            "removed_camera": {"error": "device_unavailable"},
            "stale_command": {"error": "stale_generation"},
            "retry": {"original": {"id": "trial-a", "status": "failed", "response": {"error": "expired_snapshot"}}},
            "image_sha256": "a" * 64,
        }
        first = rejection_receipt(report, "kvm", "b" * 40, "guest-a")
        report["retry"]["original"]["id"] = "trial-b"
        second = rejection_receipt(report, "kvm", "b" * 40, "guest-b")
        self.assertNotEqual(first["expired_snapshot_task_id"], second["expired_snapshot_task_id"])
        self.assertEqual(first["stable_fields_sha256"], second["stable_fields_sha256"])
        report["stopped_move"] = {"error": "adapter_failed"}
        third = rejection_receipt(report, "kvm", "b" * 40, "guest-c")
        self.assertNotEqual(first["stable_fields_sha256"], third["stable_fields_sha256"])
