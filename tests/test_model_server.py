import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from model_server.bench import (BenchmarkContextError, QWEN3_4B_SHA256, camera_tool_measurement, matching_call,
                                read_completion, select_repack, timing_fixture, timing_result)
from model_server.common import Conflict, GIB
from model_server.engine import ActivationFailure, Engine, choose_memory, engine_arguments, read_cgroup_memory
from model_server.library import copy_weight, gguf_architecture
from model_server.runtime import Controller
from studio import launch_spec
from vm_smoke import camera_prompt_registry


def gguf(architecture, tensor_count=1):
    key = b"general.architecture"
    value = architecture.encode()
    return (struct.pack("<4sIQQQ", b"GGUF", 3, tensor_count, 1, len(key)) + key
            + struct.pack("<IQ", 8, len(value)) + value)


class ModelServerTests(unittest.TestCase):
    def test_reapplying_same_performance_keeps_the_engine(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "engine.key").write_text("test")
            update = Mock()
            engine = Engine(root, root, update)
            config = {"threads": 4, "prompt_threads": 3, "repack": "auto", "decoding": "ngram", "kv_cache": "f16"}
            item = {"id": "old", "name": "Old model", "bytes": 1024, "files": [{"name": "model.gguf"}]}
            active = {"id": "old", "name": item["name"], "context": 2048, **config, "repack": False,
                      "repack_preference": "auto"}
            with patch.object(engine,"current",return_value=active), patch.object(engine, "stop_engine") as stop:
                engine.activate(item, 2048, config)
            stop.assert_not_called()
            update.assert_called_once_with(reused=True)

    def test_model_load_failure_restores_previous_registry_model(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "engine.key").write_text("test")
            engine = Engine(root, root, Mock())
            old = {"id": "old", "name": "Old model", "bytes": 1024, "files": [{"name": "model.gguf"}]}
            new = {**old, "id": "new", "name": "New model"}
            (root / "old").mkdir()
            (root / "old/manifest.json").write_text(json.dumps(old))
            wanted = {"threads": 4, "prompt_threads": 3, "repack": "auto", "decoding": "ngram", "kv_cache": "f16"}
            prior_settings = {**wanted, "repack": False, "repack_preference": "auto"}
            previous = {"id": "old", "name": old["name"], "context": 2048, **prior_settings}
            with (patch.object(engine, "current", return_value=previous),
                  patch.object(engine, "engine_cap", return_value=30 * GIB),
                  patch.object(engine, "stop_engine") as stop,
                  patch.object(engine, "launch", side_effect=[RuntimeError("load failed"), None]) as launch,
                  patch("model_server.engine.memory", return_value={"MemTotal": 32 * GIB, "MemAvailable": 28 * GIB})):
                with self.assertRaises(ActivationFailure) as failure:
                    engine.activate(new, 4096, wanted)
            self.assertEqual(failure.exception.code, "activation_restored")
            self.assertEqual(stop.call_count, 2)
            self.assertEqual(launch.call_args.args, (old, 2048, prior_settings))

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
        self.assertFalse(select_repack(measured, 4, True, "auto", cpu, context=4096, prompt_threads=4))
        self.assertTrue(select_repack(measured, 4, True, "auto", cpu, context=8192, prompt_threads=4))
        self.assertTrue(select_repack(measured, 4, True, "auto", cpu, context=4096, prompt_threads=3))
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

    def test_measurement_preserves_the_models_actual_context_limit(self):
        engine = Mock()
        details = {"type": "exceed_context_size_error", "n_prompt_tokens": 158, "n_ctx": 128}
        engine.engine_json.side_effect = HTTPError(
            "http://127.0.0.1", 400, "bad request", {},
            io.BytesIO(json.dumps({"error": details}).encode()),
        )
        with self.assertRaises(BenchmarkContextError) as refusal:
            read_completion(engine, {}, timeout=1)
        self.assertEqual((refusal.exception.prompt_tokens, refusal.exception.context_tokens), (158, 128))

    def test_camera_tools_check_carries_the_read_revision_and_weights_native_timing(self):
        requests = []

        def complete(messages, *, tools):
            requests.append((messages, tools))
            step = len(requests)
            name = "get_camera_mode" if step == 1 else "set_camera_width"
            args = {"camera_id": "front-camera"}
            if step == 2:
                fixture = json.loads(messages[-1]["content"])
                args.update(width=fixture["width"] + 160, revision=fixture["revision"])
            call = {"type": "function", "id": f"tool-{step}",
                    "function": {"name": name, "arguments": json.dumps(args)}}
            return {"choices": [{"message": {"tool_calls": [call]}}],
                    "usage": {"prompt_tokens": step * 20, "completion_tokens": step * 5 + 1},
                    "timings": {"prompt_n": step * 20, "prompt_ms": step * 100,
                                "predicted_n": step * 5, "predicted_ms": 100}}

        result = camera_tool_measurement(complete)
        self.assertEqual(result["checks"], {"read": True, "update": True})
        self.assertTrue(result["exact"])
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1][0][-1]["tool_call_id"], "tool-1")
        self.assertEqual(result["input_tokens"], 60)
        self.assertEqual(result["output_tokens"], 17)
        self.assertEqual(result["predicted_per_second"], 75)

    def test_camera_tools_skip_update_on_invalid_read_and_keep_missing_timing_unknown(self):
        calls = []

        def complete(messages, *, tools):
            calls.append(messages)
            return {"choices": [{"message": {"content": "Let me check."}}]}

        result = camera_tool_measurement(complete)
        self.assertEqual(result["checks"], {"read": False, "update": None})
        self.assertFalse(result["exact"])
        self.assertEqual(len(calls), 1)
        self.assertIsNone(result["predicted_per_second"])

        update = {"type": "function", "id": "updated", "function": {
            "name": "set_camera_width", "arguments": '{"width":800.0,"revision":"old"}'}}
        self.assertIsNone(matching_call({"tool_calls": [update]}, "set_camera_width", {"width": 800, "revision": "old"}))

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

    def test_memory_counters_keep_zero_missing_and_unlimited_distinct(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "memory.current").write_text("1073741824\n")
            (root / "memory.max").write_text("max\n")
            (root / "memory.swap.current").write_text("0\n")
            self.assertEqual(read_cgroup_memory(root), {
                "current_bytes": GIB, "peak_bytes": None, "limit_bytes": None,
                "swap_bytes": 0, "limit_unbounded": True,
            })
            (root / "memory.max").write_text("-1\n")
            self.assertIsNone(read_cgroup_memory(root)["limit_unbounded"])

    def test_launch_estimate_survives_unavailable_cgroup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for key in ("admin.key", "client.key", "engine.key"):
                (root / key).write_text("test")
            controller = Controller(root)
            controller.engine.current = Mock(return_value={"id": "first", "context": 4096})
            controller.engine.usage = Mock(return_value=None)
            controller.models.installed_models = Mock(return_value=[{"id": "first", "bytes": GIB}])
            snapshot = controller.status()
            self.assertEqual(snapshot["active"]["id"], "first")
            self.assertEqual(snapshot["engine_memory"], {"estimate_bytes": 6 * GIB})

    def test_status_drops_memory_reading_if_the_engine_switched_mid_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for key in ("admin.key", "client.key", "engine.key"):
                (root / key).write_text("test")
            controller = Controller(root)
            controller.engine.current = Mock(return_value={"id": "first", "context": 1024})

            def sample_during_switch():
                controller.new_job("activate", "second")
                controller.finish()
                return {"current_bytes": GIB}

            controller.engine.usage = sample_during_switch
            snapshot = controller.status()
            self.assertTrue(snapshot["switching"])
            self.assertIsNone(snapshot["engine_memory"])
            self.assertIsNone(snapshot["active"])

    def test_studio_starts_the_same_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            info = {"kind": "model-server", "ram": 32, "cpus": 4, "disk": 96}
            kind, command = launch_spec(info, Path(directory))
            self.assertEqual(kind, "model-server")
            self.assertEqual(command[3:9], ["install.py", "model-server", "--run", "--ram-gib", "32", "--vcpus"])
            with self.assertRaises(ValueError):
                launch_spec({**info, "ram": 31}, Path(directory))
