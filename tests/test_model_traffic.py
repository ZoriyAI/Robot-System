import json
import unittest

from model_server.traffic import BUFFER_BYTES, CAPACITY, ResponseMetrics, Traffic


ACTIVE = {"id": "qwen3-4b", "context": 4096}


def event(value):
    return b"data: " + json.dumps(value, ensure_ascii=False).encode() + b"\n\n"


class TrafficTest(unittest.TestCase):
    def test_split_sse_uses_the_first_visible_text_and_numeric_engine_metrics(self):
        stats = ResponseMetrics(True)
        content = event({"choices": [{"delta": {"content": "пример"}}]})
        first_byte = content.index("п".encode())
        stats.feed(content[:first_byte + 1], 12)
        self.assertIsNone(stats.first_text_ms)
        stats.feed(content[first_byte + 1:], 18)
        stats.feed(event({"choices": [], "usage": {"prompt_tokens": 640, "completion_tokens": 22},
                         "timings": {"predicted_per_second": 13.4}}) + b"data: [DO", 27)
        stats.feed(b"NE]\n\n", 29)
        row = stats.finish(ACTIVE, 30, 200, "completed")
        self.assertEqual((row["first_text_ms"], row["wall_ms"]), (18, 30))
        self.assertEqual((row["input_tokens"], row["output_tokens"], row["decode_tokens_per_second"]), (640, 22, 13.4))
        self.assertEqual(row["outcome"], "completed")
        self.assertNotIn("пример", json.dumps(row, ensure_ascii=False))

    def test_tool_only_stream_counts_tokens_without_inventing_first_text(self):
        metrics = ResponseMetrics(True)
        metrics.feed(event({"choices": [{"delta": {"content": " "}}]}) +
                     event({"choices": [{"delta": {"tool_calls": [{"index": 0}]}}]}) +
                     event({"usage": {"prompt_tokens": 0, "completion_tokens": 8}}) + b"data: [DONE]\n\n", 30)
        row = metrics.finish(ACTIVE, 82, 200, "completed")
        self.assertIsNone(row["first_text_ms"])
        self.assertEqual(row["input_tokens"], 0)
        self.assertEqual(row["output_tokens"], 8)
        self.assertIsNone(row["decode_tokens_per_second"])

    def test_large_sse_line_is_skipped_and_next_event_is_available(self):
        metrics = ResponseMetrics(True)
        metrics.feed(b"data: " + b"x" * BUFFER_BYTES, 20)
        self.assertTrue(metrics.dropping)
        self.assertFalse(metrics.buffer)
        metrics.feed(b"ignored\n" + event({"choices": [{"delta": {"content": "yes"}}]}) + b"data: [DONE]\n", 60)
        row = metrics.finish(ACTIVE, 65, 200, "completed")
        self.assertEqual((row["first_text_ms"], row["outcome"]), (60, "completed"))

    def test_stream_end_without_done_is_reported_as_interrupted(self):
        metrics = ResponseMetrics(True)
        metrics.feed(event({"choices": [{"delta": {"content": "leading"}}]}), 30)
        self.assertEqual(metrics.finish(ACTIVE, 31, 200, "completed")["outcome"], "interrupted")

    def test_http_body_has_totals_without_a_synthetic_first_text_time(self):
        metrics = ResponseMetrics(False)
        data = b'{"choices":[],"usage":{"prompt_tokens":25,"completion_tokens":4}}'
        metrics.feed(data[:17], 50)
        metrics.feed(data[17:], 55)
        row = metrics.finish(ACTIVE, 70, 200, "completed")
        self.assertIsNone(row["first_text_ms"])
        self.assertEqual((row["input_tokens"], row["output_tokens"]), (25, 4))

    def test_traffic_keeps_only_the_latest_window(self):
        traffic = Traffic()
        for n in range(CAPACITY + 3):
            traffic.append({"status": n})
        self.assertEqual(len(traffic.recent()), CAPACITY)
        self.assertEqual(traffic.recent()[0]["status"], CAPACITY + 2)
        self.assertEqual(traffic.recent()[-1]["status"], 3)
