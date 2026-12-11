
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from training.benchmark_table import PUBLIC_RESULTS, RELEASE_HISTORY, release_history


class ReleasePerformanceTest(TestCase):
    def test_historical_rows_and_missing_data(self):
        rows = release_history()["releases"]
        self.assertEqual([row["samples"] for row in rows], [1, 2, 1, 0, 0, 0, 1])
        self.assertAlmostEqual(rows[0]["tokens_s"], 173.06, places=1)
        self.assertEqual(rows[2]["quality"], "24/32")
        self.assertIsNone(rows[-2]["tokens_s"])
        self.assertIsNone(rows[-2]["rss_gib"])
        self.assertEqual(rows[-1]["tag"], "v0.2.0-beta.5")
        self.assertAlmostEqual(rows[-1]["tokens_s"], 180.7, places=1)
        self.assertEqual(rows[-1]["quality"], "24/32")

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
