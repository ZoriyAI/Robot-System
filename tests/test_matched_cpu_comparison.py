import copy
import unittest

from training.benchmark_table import compare_series


def series(count=5, examples=200):
    rows = []
    for pair in range(count):
        order = ("baseline", "candidate") if pair % 2 == 0 else ("candidate", "baseline")
        for variant in order:
            baseline = variant == "baseline"
            rows.append({
                "variant": variant, "receipt_sha256": f"{len(rows)+1:064x}",
                "environment_sha256": "a"*64, "model_sha256": "b"*64,
                "corpus_sha256": "c"*64, "model_revision": "fixed-revision",
                "ram_gib": 20, "vcpus": 4, "threads": 4, "batch": 4,
                "epochs": 4, "train_examples": 32, "hypervisor": "QEMU/KVM",
                "gpu_passthrough": False, "dependency_set": "locked", "dtype": "float32",
                "source_commit": "d"*40 if baseline else "e"*40,
                "microbatch": 4 if baseline else 2, "activation_checkpointing": False,
                "seed": pair % 3, "result": "pass", "adapter_reloaded": True,
                "elapsed_ms": 1000 if baseline else 2000, "input_tokens": 100,
                "steps": 32, "peak_rss_kib": 2*1024**2 if baseline else 1024**2,
                "heldout_after": {"examples": examples, "correct": examples//2, "loss": 0.5},
            })
    return {"scope": "Synthetic fixture, not a benchmark", "lora": rows}


class MatchedComparisonTest(unittest.TestCase):
    def test_matched_pairs_report_tradeoff_without_speed_claim(self):
        result = compare_series(series())
        self.assertTrue(result["minimum_evidence_complete"])
        self.assertEqual(result["successful_pairs"], 5)
        self.assertEqual(result["candidate_minus_baseline"]["tokens_s"], {"median": -50, "min": -50, "max": -50})
        self.assertEqual(result["candidate_minus_baseline"]["rss_gib"]["median"], -1)
        self.assertEqual(result["candidate_minus_baseline"]["accuracy"]["median"], 0)

    def test_reject_order_duplicate_environment_and_changed_work(self):
        for key, value, message in (
            ("variant", "baseline", "alternate"),
            ("receipt_sha256", f"{1:064x}", "Duplicate"),
            ("environment_sha256", "f"*64, "Unmatched"),
            ("input_tokens", 99, "Measured work"),
            ("seed", False, "integer seed"),
            ("dtype", "", "workload metadata"),
            ("microbatch", 1, "Variant settings"),
        ):
            with self.subTest(key=key):
                data = series()
                data["lora"][1 if key != "microbatch" else 2][key] = value
                with self.assertRaisesRegex(ValueError, message):
                    compare_series(data)

    def test_failure_visible_and_excluded_from_paired_statistics(self):
        data = series(6)
        failed = data["lora"][1]
        failed["result"] = "fail"
        for key in ("elapsed_ms", "heldout_after", "adapter_reloaded", "peak_rss_kib", "input_tokens", "steps"):
            del failed[key]
        result = compare_series(data)
        self.assertEqual(result["attempted_pairs"], 6)
        self.assertEqual(result["successful_pairs"], 5)
        self.assertEqual(result["pairs"][0]["status"]["candidate"], "fail")
        self.assertFalse(result["minimum_evidence_complete"])
        self.assertTrue(any("failed" in reason for reason in result["review_blockers"]))

    def test_small_series_and_invalid_metrics(self):
        result = compare_series(series(2, 32))
        self.assertEqual(len(result["review_blockers"]), 3)
        for key, value in (("elapsed_ms", 0), ("adapter_reloaded", False)):
            data = copy.deepcopy(series())
            data["lora"][0][key] = value
            with self.assertRaises(ValueError):
                compare_series(data)
        data = series()
        data["lora"][0]["heldout_after"]["loss"] = float("nan")
        with self.assertRaisesRegex(ValueError, "held-out"):
            compare_series(data)
