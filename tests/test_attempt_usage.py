import json
import unittest
from unittest.mock import Mock, patch

from service_node.attempt_usage import observed_usage, validated_usage
from service_node.shared_attempts import task_attempt_metrics, usage_key


def event(step, input_tokens, output_tokens, reasoning=0):
    return {"id": step, "sessionID": "session", "tokens": {"input": input_tokens, "output": output_tokens,
                                                           "reasoning": reasoning, "cache": {"read": 3, "write": 0}}}


class AttemptUsageTest(unittest.TestCase):
    def test_duplicate_steps_are_counted_once_and_missing_counters_are_partial(self):
        one = event("first", 25, 14)
        two = event("second", 71, 52)
        absent = event("third", None, 50)
        usage = observed_usage([one, two, one, absent])
        self.assertEqual((usage["observed_steps"], usage["metered_steps"]), (3, 2))
        self.assertEqual((usage["input_tokens"], usage["output_tokens"], usage["cache_read_tokens"]), (96, 66, 6))
        self.assertEqual(usage["reasoning_tokens"], 0)
        self.assertEqual(validated_usage(usage), usage)

    def test_conflicting_duplicate_has_no_known_total(self):
        self.assertIsNone(observed_usage([event("same", 10, 20), event("same", 10, 45)]))
        self.assertIsNone(observed_usage([event("unknown", True, 20)]))

    def test_summary_of_old_receipts_keeps_unknown_tokens(self):
        attempt = self.receipt("agent-attempt-" + "a" * 32)
        node = Mock()
        node.task_operation.return_value = {"items": [], "page": {"truncated": False}}
        with patch("service_node.shared_attempts.read_attempts", return_value=self.view([attempt])):
            report = task_attempt_metrics(node, attempt["task_id"])
        self.assertEqual(report["outcomes"]["awaiting_review"], 1)
        self.assertEqual(report["adapter_ms_sum"], 9999)
        self.assertEqual(report["usage"]["attempts_with_counters"], 0)
        self.assertFalse(report["usage"]["coverage_complete"])
        self.assertIsNone(report["usage"]["known_totals"]["input_tokens"])

    def test_measured_zero_survives_and_companion_must_match_receipt_hash(self):
        attempt = self.receipt("agent-attempt-" + "a" * 32)
        second = self.receipt("agent-attempt-" + "b" * 32, "runner_failed")
        key = usage_key(attempt["receipt_id"])
        note = {"schema": 1, "task_id": attempt["task_id"], "receipt_id": attempt["receipt_id"],
                "receipt_sha256": attempt["receipt_sha256"], "usage": observed_usage([event("first", 516, 0)])}
        page = {"items": [{"key": key}], "page": {"truncated": False}}
        node = Mock()
        stored = {"key": key, "version": 1, "role": "work", "body": json.dumps(note)}
        node.task_operation.side_effect = [page, stored]
        with patch("service_node.shared_attempts.read_attempts", return_value=self.view([attempt, second])):
            report = task_attempt_metrics(node, attempt["task_id"])
            self.assertEqual(report["attempts"], 2)
            self.assertEqual(report["outcomes"]["runner_failed"], 1)
            self.assertEqual(report["usage"]["known_totals"]["output_tokens"], 0)
            self.assertEqual(report["usage"]["fully_metered_attempts"], 1)
            self.assertFalse(report["usage"]["coverage_complete"])
            note["receipt_sha256"] = "b" * 64
            node.task_operation.side_effect = [page, {**stored, "body": json.dumps(note)}]
            with self.assertRaisesRegex(ValueError, "teamAttemptUsage"):
                task_attempt_metrics(node, attempt["task_id"])

    @staticmethod
    def receipt(reference, outcome="awaiting_review"):
        return {"receipt_id": reference, "task_id": "01234567-0123-4321-8123-0123456789ab", "receipt_sha256": "a" * 64,
                "outcome": outcome, "elapsed_ms": 9999}

    @staticmethod
    def view(attempts):
        return {"enabled": True, "attempts": attempts, "truncated": False}
