
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from training.benchmark_table import PUBLIC_RESULTS, RELEASE_HISTORY, release_history


class ReleasePerformanceTest(TestCase):
    def test_historical_rows_and_missing_data(self):
        rows = {row["tag"]: row for row in release_history()["releases"]}
        self.assertAlmostEqual(rows["v0.1.0-alpha.1"]["tokens_s"], 173.06, places=1)
        self.assertEqual(rows["v0.1.0-alpha.2"]["samples"], 2)
        self.assertEqual(rows["v0.2.0-beta.1"]["quality"], "24/32")
        for record in (row for row in rows.values() if not row["samples"]):
            self.assertIsNone(record["tokens_s"])
            self.assertIsNone(record["rss_gib"])
        measured = rows["v0.2.0-beta.5"]
        self.assertAlmostEqual(measured["tokens_s"], 180.7, places=1)
        self.assertEqual(measured["quality"], "24/32")
        self.assertEqual(rows["v0.2.0-beta.6"]["samples"], 0)

    def test_reject_reused_and_mismatched_receipts(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.json"
            original = json.loads(RELEASE_HISTORY.read_text())
            original["releases"][-1]["receipts"] = original["releases"][0]["receipts"]
            path.write_text(json.dumps(original))
            with self.assertRaisesRegex(ValueError, "reused"):
                release_history(path)
            original["releases"][-1]["receipts"] = []
            original["profile"]["ram_gib"] = 30
            path.write_text(json.dumps(original))
            with self.assertRaisesRegex(ValueError, "reference workload"):
                release_history(path)
