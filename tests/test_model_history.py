"""Persistence and redaction for the Model Server dashboard's real measurements."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from model_server.history import CAPACITY, History


def measurement(wall_ms=18):
    return {"workload": "camera-tools", "exact": False, "prompt": "owner request",
            "checks": {"read": False, "update": None, "private": "private response"},
            "wall_ms": wall_ms, "predicted_per_second": 0, "prompt_per_second": float("inf"),
            "settings": {"id": "qwen3-4b", "name": "/home/owner/model", "thread_key": "credential",
                         "context": 4096, "threads": 4, "prompt_threads": 8,
                         "repack": False, "decoding": "standard", "kv_cache": "f16"}}


class ModelHistoryTests(unittest.TestCase):
    def test_reopened_history_has_only_public_fields(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "measurements.json"
            history = History(path)
            self.assertEqual(history.recent(), [])
            self.assertFalse(path.exists())
            row = history.append(measurement())
            self.assertEqual(History(path).recent(), [row])
            self.assertEqual(row["checks"], {"read": False, "update": None})
            self.assertEqual(row["predicted_per_second"], 0)
            self.assertIsNone(row["prompt_per_second"])
            self.assertEqual(row["settings"]["prompt_threads"], 8)
            for secret in ("owner request", "private response", "/home/owner/model", "credential"):
                self.assertNotIn(secret, path.read_text())

    def test_concurrent_updates_keep_the_latest_completed_writes(self):
        with TemporaryDirectory() as folder:
            history = History(Path(folder) / "measurements.json")
            with ThreadPoolExecutor(max_workers=4) as pool:
                first = set(row["id"] for row in pool.map(history.append, [measurement()] * CAPACITY))
            self.assertEqual({row["id"] for row in history.recent()}, first)
            latest = history.append(measurement(wall_ms=72))
            stored = history.recent()
            self.assertEqual(stored[0], latest)
            self.assertEqual(len(stored), CAPACITY)
            self.assertEqual(len(first & {row["id"] for row in stored}), CAPACITY - 1)

    def test_corrupted_history_survives_failed_append(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "measurements.json"
            path.write_text('{"schema_version": 1, "records": [{}]}')
            initial = path.read_bytes()
            with self.assertRaises(KeyError):
                History(path).append(measurement())
            self.assertEqual(path.read_bytes(), initial)
