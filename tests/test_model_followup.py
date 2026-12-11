"""Follow-up measurement verifies both streamed answers and cache readings."""

import io
import json
from threading import Lock
import unittest

from model_server.bench import measure, registry_fixture


class FollowupEngine:
    def __init__(self):
        self.request = Lock()
        self.calls = []

    def current(self):
        return {"id": "qwen3-4b", "context": 4096}

    def engine_json(self, path, body, timeout):
        self.calls.append((path, body))
        wanted = 31 if body["cache_prompt"] else 21
        content = json.dumps(registry_fixture()[wanted])
        parts = [content[:20], content[20:]]
        items = [{"choices": [{"delta": {"content": part}}]} for part in parts]
        items.append({"timings": {"cache_n": 1781 if wanted == 31 else 0, "predicted_per_second": 9.4},
                      "usage": {"prompt_tokens": 1789, "completion_tokens": 42}, "choices": []})
        stream = b"".join(b"data: " + json.dumps(item).encode() + b"\n\n" for item in items)
        return io.BytesIO(stream + b"data: [DONE]\n\n")


class FollowupTests(unittest.TestCase):
    def test_same_registry_prefix_is_measured_with_cache_disabled_then_enabled(self):
        engine = FollowupEngine()
        result = measure(engine, "registry-followup", lambda: False)
        self.assertTrue(result["exact"])
        self.assertTrue(result["cold_exact"])
        self.assertEqual(result["cached_prompt_tokens"], 1781)
        self.assertGreaterEqual(result["cold_first_visible_ms"], 0)
        self.assertGreaterEqual(result["first_visible_ms"], 0)
        self.assertEqual(result["predicted_per_second"], 9.4)
        cold, warm = [body for _, body in engine.calls]
        self.assertEqual(cold["messages"][0], warm["messages"][0])
        self.assertNotEqual(cold["messages"][1], warm["messages"][1])
        self.assertFalse(cold["cache_prompt"])
        self.assertTrue(warm["cache_prompt"])
        self.assertFalse(engine.request.locked())
