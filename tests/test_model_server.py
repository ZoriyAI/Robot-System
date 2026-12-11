import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest

from model_server.runtime import (Conflict, Controller, GIB, QWEN3_4B_SHA256, choose_memory, copy_weight,
                                  engine_arguments, gguf_architecture, select_repack, timing_fixture, timing_result)
from studio import launch_spec
from vm_smoke import camera_prompt_registry


def gguf(architecture, tensor_count=1):
    key = b"general.architecture"
    value = architecture.encode()
    return (struct.pack("<4sIQQQ", b"GGUF", 3, tensor_count, 1, len(key)) + key
            + struct.pack("<IQ", 8, len(value)) + value)


class ModelServerTests(unittest.TestCase):
    def test_memory_reserve_and_repack(self):
        weights = 17 * GIB
        self.assertTrue(choose_memory(weights, 8192, 54 * GIB, 56 * GIB))
        self.assertFalse(choose_memory(weights, 8192, 27 * GIB, 29 * GIB))
        with self.assertRaisesRegex(ValueError, "Current engine budget"):
            choose_memory(weights, 8192, 27 * GIB, 20 * GIB)

    def test_repack_uses_measured_preset_and_respects_memory(self):
        measured = {"files": [{"sha256": QWEN3_4B_SHA256}]}
        other = {"files": [{"sha256": "0" * 64}]}
        cpu = "Intel(R) Core(TM) i5-13400F"
        self.assertFalse(select_repack(measured, 8, True, "auto", cpu))
        self.assertTrue(select_repack(measured, 4, True, "auto", cpu))
        self.assertTrue(select_repack(measured, 8, True, "auto", "AMD EPYC"))
        self.assertTrue(select_repack(other, 8, True, "auto", cpu))
        self.assertFalse(select_repack(other, 8, False, "auto", cpu))
        self.assertFalse(select_repack(other, 8, True, "off", cpu))

    def test_camera_action_prompt_uses_only_its_device_contract(self):
        mode = {"operation": "camera.set_mode", "arguments": {"width": 640, "height": 480}}
        registry = {"lease": "not in model input", "devices": [
            {"id": "front", "kind": "camera", "generation": 7, "capabilities": [
                {**mode, "timeout": 4}, {"operation": "camera.read"},
            ]},
            {"id": "drive", "kind": "drive", "generation": 8, "capabilities": []},
        ]}
        self.assertEqual(camera_prompt_registry(registry), {"devices": [
            {"id": "front", "kind": "camera", "generation": 7, "capabilities": [mode]},
        ]})

    def test_legacy_engine_settings_and_opt_in_cache(self):
        cfg = {"file": "/models/current.gguf", "context": 8192, "threads": 4, "id": "current", "repack": True}
        old = engine_arguments("/engine/llama-server", cfg)
        self.assertEqual(old[old.index("-tb") + 1], "4")
        self.assertNotIn("--cache-type-k", old)
        tuned = engine_arguments("/engine/llama-server", {
            **cfg, "prompt_threads": 3, "repack": False, "decoding": "ngram", "kv_cache": "q8_0",
        })
        self.assertEqual(tuned[tuned.index("-tb") + 1], "3")
        self.assertEqual(tuned[tuned.index("--spec-type") + 1], "ngram-simple")
        self.assertIn("--no-repack", tuned)
        self.assertEqual(tuned[-6:], ["--flash-attn", "on", "--cache-type-k", "q8_0", "--cache-type-v", "q8_0"])

    def test_speed_probe_checks_reference_and_reports_native_timings(self):
        _, expected = timing_fixture("repeated-json")
        self.assertEqual(len(expected["records"]), 8)
        completion = {"choices": [{"message": {"content": "```json\n" + json.dumps(expected) + "\n```"}}],
                      "timings": {"predicted_per_second": 15.5, "prompt_per_second": float("nan")},
                      "usage": {"prompt_tokens": 132, "completion_tokens": 120}}
        result = timing_result(completion, expected)
        self.assertTrue(result["exact"])
        self.assertEqual(result["predicted_per_second"], 15.5)
        self.assertEqual(result["output_tokens"], 120)
        self.assertIsNone(result["prompt_per_second"])
        self.assertFalse(timing_result(completion, timing_fixture("registry")[1])["exact"])
        with self.assertRaises(ValueError):
            timing_fixture("unknown")

    def test_gguf_header_and_digest(self):
        data = gguf("qwen3")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            size = []
            exact = hashlib.sha256(data).hexdigest()
            accepted = root / "model.gguf"
            self.assertEqual(copy_weight(io.BytesIO(data), accepted, len(data), size.append, exact), exact)
            self.assertEqual(gguf_architecture(accepted), "qwen3")
            self.assertEqual(sum(size), len(data))
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                copy_weight(io.BytesIO(data), root / "bad.gguf", len(data), size.append, "0" * 64)
            part = root / "split.gguf"
            part.write_bytes(gguf("qwen4exp", tensor_count=0))
            with self.assertRaisesRegex(ValueError, "Invalid GGUF header"):
                gguf_architecture(part)
            self.assertEqual(gguf_architecture(part, allow_metadata_only=True), "qwen4exp")
            part.write_bytes(gguf("glm4moelite"))
            with self.assertRaisesRegex(ValueError, "cannot load"):
                gguf_architecture(part)

    def test_single_operation_and_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for key in ("admin.key", "client.key", "engine.key"):
                (root / key).write_text("test")
            controller = Controller(root)
            controller.new_job("activate", "first")
            self.assertTrue(controller.switching)
            with self.assertRaises(Conflict):
                controller.new_job("activate", "second")
            controller.finish("test failure")
            self.assertFalse(controller.switching)
            self.assertEqual(controller.job["state"], "error")
            controller.new_job("stop", "first")
            controller.finish()
            self.assertEqual(controller.job["state"], "done")

    def test_studio_starts_the_same_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            info = {"kind": "model-server", "ram": 32, "cpus": 4, "disk": 96}
            kind, command = launch_spec(info, Path(directory))
            self.assertEqual(kind, "model-server")
            self.assertEqual(command[3:9], ["install.py", "model-server", "--run", "--ram-gib", "32", "--vcpus"])
            with self.assertRaises(ValueError):
                launch_spec({**info, "ram": 31}, Path(directory))
