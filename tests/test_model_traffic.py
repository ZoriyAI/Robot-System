from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from threading import Event, Lock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from model_server.runtime import Controller, Handler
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

    def test_detects_reasoning_at_the_limit_without_retaining_the_text(self):
        metrics = ResponseMetrics(True)
        metrics.feed(event({"choices": [{"delta": {"reasoning_content": "private reasoning"}}]}), 10)
        metrics.feed(event({"choices": [{"delta": {}, "finish_reason": "length"}]}) + b"data: [DONE]\n", 20)
        row = metrics.finish(ACTIVE, 20, 200, "completed")
        self.assertTrue(row["output_limit_before_reply"])
        self.assertEqual(row["outcome"], "completed")
        self.assertIsNone(row["first_text_ms"])
        self.assertNotIn("private reasoning", json.dumps(row))

    def test_only_complete_reasoning_without_a_reply_or_tool_sets_the_warning(self):
        cases = [
            ("visible text", event({"choices": [{"delta": {"content": "result"}}]}), "length", True),
            ("tool", event({"choices": [{"delta": {"tool_calls": [{"index": 0}]}}]}), "length", True),
            ("refusal", event({"choices": [{"delta": {"refusal": "response"}}]}), "length", True),
            ("ordinary stop", b"", "stop", True),
            ("missing done", b"", "length", False),
            ("malformed event", b"data: {\n", "length", True),
            ("oversized event", b"data: " + b"x" * BUFFER_BYTES + b"\n", "length", True),
        ]
        for name, middle, finish, done in cases:
            with self.subTest(name=name):
                metrics = ResponseMetrics(True)
                metrics.feed(event({"choices": [{"delta": {"reasoning": "thinking"}}]}), 10)
                metrics.feed(middle + event({"choices": [{"finish_reason": finish}]}), 19)
                if done:
                    metrics.feed(b"data: [DONE]\n", 20)
                self.assertFalse(metrics.finish(ACTIVE, 20, 200, "completed")["output_limit_before_reply"])

    def test_nonstream_reasoning_limit_leaves_first_visible_time_unset(self):
        metrics = ResponseMetrics(False)
        data = {"choices": [{"message": {"reasoning_content": "reasoning", "content": None},
                             "finish_reason": "length"}]}
        metrics.feed(json.dumps(data).encode(), 50)
        row = metrics.finish(ACTIVE, 57, 200, "completed")
        self.assertTrue(row["output_limit_before_reply"])
        self.assertIsNone(row["first_text_ms"])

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


class ObservedRequestLock:
    def __init__(self):
        self.lock = Lock()
        self.waiting = Event()

    def acquire(self, blocking=True, timeout=-1):
        if blocking and timeout >= 0:
            self.waiting.set()
        return self.lock.acquire(blocking, timeout)

    def release(self):
        self.lock.release()


class ChatAdmissionTest(unittest.TestCase):
    def setUp(self):
        self.controller = Controller.__new__(Controller)
        self.controller.engine = SimpleNamespace(request=ObservedRequestLock())
        self.controller.waiting_chat = Lock()
        self.controller.switching = False

    def test_context_rejection_records_only_the_verified_engine_counts(self):
        handler = Handler.__new__(Handler)
        handler.server = SimpleNamespace(controller=self.controller)
        handler.json = Mock()
        self.controller.traffic = Traffic()
        self.controller.engine.current = lambda: ACTIVE
        payload = {"error": {"type": "exceed_context_size_error", "n_prompt_tokens": 10012,
                             "n_ctx": 8192, "message": "private upstream diagnostic"}}
        self.controller.engine.engine_json = Mock(side_effect=HTTPError(
            "http://127.0.0.1", 400, "Bad Request", {}, BytesIO(json.dumps(payload).encode())))

        handler.proxy_chat({"model": ACTIVE["id"], "messages": [{"role": "user", "content": "private prompt"}]})

        status, response = handler.json.call_args.args
        self.assertEqual(status, 400)
        error = response["error"]
        self.assertEqual((error["code"], error["prompt_tokens"], error["context_tokens"]),
                         ("context_length_exceeded", 10012, 8192))
        row, = self.controller.traffic.recent()
        self.assertEqual((row["outcome"], row["status"]), ("context_length_exceeded", 400))
        self.assertEqual((row["input_tokens"], row["context"], row["output_tokens"]), (10012, 8192, None))
        self.assertNotIn("private", json.dumps([response, row]))
        request = self.controller.engine.request
        self.assertTrue(request.acquire(blocking=False))
        request.release()

    def test_one_client_waits_and_extra_requests_get_a_clear_refusal(self):
        request_lock = self.controller.engine.request
        self.assertEqual(self.controller.reserve_chat(), (0, None))
        with ThreadPoolExecutor(max_workers=1) as worker:
            queued = worker.submit(self.controller.reserve_chat)
            try:
                self.assertTrue(request_lock.waiting.wait(2))
                self.assertEqual(self.controller.reserve_chat(), (0, "queue_full"))
            finally:
                request_lock.release()
            elapsed, refusal = queued.result(timeout=2)
        self.assertGreater(elapsed, 0)
        self.assertIsNone(refusal)
        request_lock.release()
        self.assertEqual(self.controller.reserve_chat(), (0, None))
        request_lock.release()

    def test_waiter_never_enters_a_switch_that_started_during_its_wait(self):
        request_lock = self.controller.engine.request
        self.assertEqual(self.controller.reserve_chat(), (0, None))
        with ThreadPoolExecutor(max_workers=1) as worker:
            queued = worker.submit(self.controller.reserve_chat)
            try:
                self.assertTrue(request_lock.waiting.wait(2))
                self.controller.switching = True
                self.assertEqual(self.controller.reserve_chat(), (0, "switching"))
            finally:
                request_lock.release()
            _, refusal = queued.result(timeout=2)
        self.assertEqual(refusal, "switching")
        self.assertTrue(request_lock.acquire(blocking=False))
        request_lock.release()

    def test_expired_wait_vacates_the_waiting_place(self):
        request_lock = self.controller.engine.request
        request_lock.acquire()
        self.addCleanup(request_lock.release)
        with patch("model_server.runtime.CHAT_WAIT_SECONDS", 0):
            self.assertEqual(self.controller.reserve_chat()[1], "wait_timeout")
            self.assertEqual(self.controller.reserve_chat()[1], "wait_timeout")
        metrics = ResponseMetrics(True)
        rejected = metrics.finish(None, 12004, 429, "wait_timeout", queue_ms=12001)
        self.assertEqual((rejected["queue_ms"], rejected["wall_ms"]), (12001, 12004))
        self.assertIsNone(rejected["model"])
        self.assertIsNone(rejected["first_text_ms"])
