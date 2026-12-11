import hashlib
import io
from pathlib import Path
import struct
import tempfile
import unittest

from model_server.runtime import Conflict, Controller, GIB, choose_memory, copy_weight, gguf_architecture
from studio import launch_spec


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
