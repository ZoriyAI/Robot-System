"""Regression coverage for GGUF-derived RAM estimates and older libraries."""

from io import BytesIO
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from model_server.capacity import gguf_layout, kv_cache_size, memory_profile
from model_server.common import GIB
from model_server.engine import choose_memory
from model_server.library import ModelLibrary, read_gguf_header, read_gguf_metadata


MIB = 1024**2
PROPERTIES = {"qwen3.block_count": 36, "qwen3.attention.head_count_kv": 8,
              "qwen3.attention.key_length": 128, "qwen3.attention.value_length": 128}


def metadata_file(path, entries):
    def string(value):
        data = value.encode("utf-8")
        return struct.pack("<Q", len(data)) + data

    data = b"GGUF" + struct.pack("<IQQ", 3, 1, len(entries))
    for key, value in entries:
        data += string(key)
        data += struct.pack("<II", 4, value) if type(value) is int else struct.pack("<I", 8) + string(value)
    path.write_bytes(data + bytes(24))


class CapacityTest(unittest.TestCase):
    def test_qwen3_single_slot_matches_the_engine_storage_types(self):
        layout = gguf_layout("qwen3", PROPERTIES)
        self.assertEqual(kv_cache_size(layout, 4096, "f16"), 576 * MIB)
        self.assertEqual(kv_cache_size(layout, 4096, "q8_0"), 306 * MIB)
        self.assertEqual(kv_cache_size(layout, 4097, "f16"), 612 * MIB)
        self.assertEqual(kv_cache_size(layout, 32768, "f16"), 4608 * MIB)

    def test_optional_metadata_preserves_a_safe_fallback(self):
        unsafe = dict(PROPERTIES, **{"qwen3.block_count": True})
        self.assertIsNone(gguf_layout("qwen3", unsafe))
        self.assertIsNone(gguf_layout("qwen3next", PROPERTIES))
        p = memory_profile(GIB, 4096, {"architecture": []}, "q8_0")
        self.assertEqual(p["estimated"], 6 * GIB)
        self.assertIsNone(p["kv_bytes"])

    def test_known_qwen3_uses_the_selected_cache_and_retains_the_ram_cap(self):
        layout = gguf_layout("qwen3", PROPERTIES)
        general = memory_profile(17 * GIB, 32768)
        known = memory_profile(17 * GIB, 32768, layout, "f16")
        small = memory_profile(17 * GIB, 32768, layout, "q8_0")
        self.assertGreater(general["estimated"], known["estimated"])
        self.assertGreater(known["estimated"], small["estimated"])
        self.assertFalse(choose_memory(17 * GIB, 32768, 26 * GIB, 29 * GIB, layout=layout))
        with self.assertRaisesRegex(ValueError, "Current engine budget"):
            choose_memory(17 * GIB, 32768, 21 * GIB, 29 * GIB, layout=layout)

    def test_suggests_a_selectable_lower_context_at_the_current_budget(self):
        layout = gguf_layout("qwen3", PROPERTIES)
        weight = 6 * GIB
        cap = 14 * GIB
        budget = memory_profile(weight, 4096, layout, "f16")["estimated"]
        stats = {"MemTotal": 16 * GIB, "MemAvailable": budget + 2 * GIB}

        def plan(context, cache, engine_cap=cap, selected_layout=layout):
            sample = stats, engine_cap, 12 * GIB
            return ModelLibrary.resources(weight, context, sample, selected_layout, cache)["ram"]

        f16 = plan(8192, "f16")
        q8 = plan(8192, "q8_0")
        self.assertEqual((f16["fit"], f16["budget"], f16["suggested_context"]), ("recheck", budget, 4096))
        self.assertEqual((q8["fit"], q8["suggested_context"]), ("recheck", 7168))
        self.assertEqual(plan(4096, "f16")["fit"], "ready")
        self.assertIsNone(plan(4096, "f16")["suggested_context"])
        self.assertIsNone(plan(8192, "f16", engine_cap=9 * GIB)["suggested_context"])
        self.assertEqual(plan(8192, "q8_0", selected_layout=None)["suggested_context"], 1024)
        self.assertIsNone(plan(1024, "f16", engine_cap=9 * GIB)["suggested_context"])

    def test_legacy_metadata_is_used_without_rewriting_the_library(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "catalog.json"
            catalog.write_text("[]")
            lib = ModelLibrary(root / "models", catalog, lambda **_: None, lambda _: None)
            folder = lib.lib / "sample"
            folder.mkdir()
            file = folder / "model.gguf"
            manifest = folder / "manifest.json"
            metadata_file(file, [*PROPERTIES.items(), ("general.architecture", "qwen3")])
            model = {"id": "sample", "architecture": "qwen3", "name": "Sample",
                     "files": [{"name": file.name, "bytes": file.stat().st_size}], "bytes": file.stat().st_size}
            manifest.write_text(json.dumps(model))
            before = manifest.read_bytes()
            detail = lib.for_launch("sample")
            self.assertEqual(detail["kv_layout"], gguf_layout("qwen3", PROPERTIES))
            self.assertEqual(manifest.read_bytes(), before)
            with file.open("ab") as source:
                source.write(b"changed")
            self.assertNotIn("kv_layout", lib.for_launch("sample"))

    def test_duplicate_cache_metadata_is_not_used_for_admission(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "model.gguf"
            metadata_file(path, [("general.architecture", "qwen3"), *PROPERTIES.items(),
                                 ("qwen3.attention.head_count_kv", "unknown")])
            self.assertEqual(read_gguf_header(path, collect_layout=True), ("qwen3", None))

    def test_prefix_accepts_found_layout_and_rejects_observed_duplicate_fields(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "model.gguf"
            entries = [("general.architecture", "qwen3"), *PROPERTIES.items()]
            metadata_file(path, [*entries, ("tokenizer.sample", "x" * 1024)])
            truncated = path.read_bytes()[:-500]
            self.assertEqual(read_gguf_metadata(BytesIO(truncated), len(truncated), collect_layout=True, prefix=True),
                             ("qwen3", gguf_layout("qwen3", PROPERTIES)))
            with self.assertRaisesRegex(ValueError, "Truncated"):
                read_gguf_metadata(BytesIO(truncated), len(truncated), collect_layout=True)
            metadata_file(path, [*entries, ("qwen3.attention.head_count_kv", 8), ("tokenizer.sample", "x" * 1024)])
            truncated = path.read_bytes()[:-500]
            self.assertEqual(read_gguf_metadata(BytesIO(truncated), len(truncated), collect_layout=True, prefix=True),
                             ("qwen3", None))

    def test_hub_fetches_model_metadata_only_for_selected_variant(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "catalog.json"
            catalog.write_text("[]")
            lib = ModelLibrary(root / "models", catalog, lambda **_: None, lambda _: None)
            remote = {"bytes": GIB, "repo": "example/Model", "revision": "a" * 40}
            items = [{**remote, "id": f"model-{i}", "name": f"Model {i}",
                      "files": [{"path": f"file-{i}.gguf", "bytes": GIB}]} for i in (1, 2)]
            layout = gguf_layout("qwen3", PROPERTIES)
            with (patch("model_server.library.hub.inspect_link", return_value=items),
                  patch("model_server.library.hub_model_layout", return_value=layout) as peek):
                result = lib.preview({"source": "hub", "url": "fixture", "variant": "model-2", "kv_cache": "q8_0",
                                      "context": 4096}, lambda stats: 20 * GIB)
            peek.assert_called_once_with(remote["repo"], remote["revision"], "file-2.gguf", GIB)
            self.assertIsNone(result["variants"][0]["ram"]["kv_bytes"])
            self.assertEqual(result["variants"][1]["ram"]["kv_bytes"], 306 * MIB)
