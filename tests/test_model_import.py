import hashlib
import io
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from model_server import hub_import
from model_server.common import CHUNK, GIB
from model_server.library import DISK_RESERVE
from model_server.runtime import Controller


def model_bytes(index=0, count=1):
    def string(data):
        return struct.pack("<Q", len(data)) + data

    architecture = b"" if index else string(b"general.architecture") + struct.pack("<I", 8) + string(b"llama")
    return (struct.pack("<4sIQQ", b"GGUF", 3, 1, 2 + bool(architecture)) + architecture
            + string(b"split.no") + struct.pack("<IH", 2, index)
            + string(b"split.count") + struct.pack("<IH", 2, count)
            + string(b"weights") + struct.pack("<IQIQ", 1, 1, 0, 0))


def sibling(path, contents):
    return {"rfilename": path, "size": len(contents),
            "lfs": {"sha256": hashlib.sha256(contents).hexdigest(), "size": len(contents)}}


class HubImportTest(unittest.TestCase):
    def setUp(self):
        self.commit = "1" * 40
        self.stem = "small/Q4_K_M"
        self.paths = [f"{self.stem}-{index:05d}-of-00002.gguf" for index in (1, 2)]
        self.parts = [model_bytes(0, 2), model_bytes(1, 2)]
        self.data = {"id": "example/Models", "sha": self.commit, "gated": False, "private": False,
                     "siblings": [sibling(path, payload) for path, payload in zip(self.paths, self.parts)]}

    def test_hub_reference_and_files_are_pinned_as_one_variant(self):
        self.data["siblings"] += [sibling("mmproj-Q4.gguf", b"0" * 64), {"rfilename": "unverified.gguf"}]
        source = "https://huggingface.co/example/Models/blob/main/" + self.paths[1]
        with patch.object(hub_import, "read_metadata", return_value=self.data) as lookup:
            variant, = hub_import.inspect_link(source)
        lookup.assert_called_once_with("example/Models", "main")
        self.assertEqual([part["path"] for part in variant["files"]], self.paths)
        self.assertEqual(variant["bytes"], sum(map(len, self.parts)))
        self.assertTrue(variant["url"].endswith(f"/resolve/{self.commit}/{self.paths[0]}"))
        self.assertEqual(hub_import.select_variants(self.data, directory="small"), [variant])

    def test_import_rejects_unavailable_complete_set_and_unapproved_urls(self):
        self.data["siblings"].pop()
        with self.assertRaisesRegex(hub_import.ImportIssue, "No complete GGUF"):
            hub_import.select_variants(self.data)
        with self.assertRaisesRegex(hub_import.ImportIssue, "requires Hugging Face access"):
            hub_import.select_variants({**self.data, "gated": "manual"})
        with self.assertRaisesRegex(hub_import.ImportIssue, "Paste a public Hugging Face"):
            hub_import.parse_link("https://example.com/models/sample.gguf")
        with self.assertRaisesRegex(hub_import.ImportIssue, "Use a Hugging Face link"):
            hub_import.upload_identity(Path(self.paths[0]).name)
        with patch.object(hub_import, "read_metadata", return_value={**self.data, "sha": "2" * 40}):
            with self.assertRaisesRegex(hub_import.ImportIssue, "requested revision"):
                hub_import.inspect_link(f"https://huggingface.co/example/Models/tree/{self.commit}")

    def test_split_publication_is_all_or_nothing(self):
        item, = hub_import.select_variants(self.data)
        with tempfile.TemporaryDirectory() as temp:
            controller = self.controller(temp)
            controller.new_job("import", item["id"], item["bytes"])
            with patch.object(hub_import, "open_weight", side_effect=[io.BytesIO(self.parts[0]), io.BytesIO(b"")]):
                with self.assertRaisesRegex(ValueError, "before the declared file size"):
                    controller.models.download_item(item)
            self.assertEqual(list(controller.models.lib.iterdir()), [])
            self.assertEqual(controller.models.installed_models(), [])
            controller.finish("interrupted")

            controller.new_job("import", item["id"], item["bytes"])
            with patch.object(hub_import, "open_weight", side_effect=map(io.BytesIO, self.parts)):
                controller.models.download_item(item)
            controller.finish()
            stored, = controller.models.installed_models()
            self.assertEqual(stored["revision"], self.commit)
            self.assertEqual(stored["architecture"], "llama")
            self.assertEqual([part["sha256"] for part in stored["files"]],
                             [hashlib.sha256(payload).hexdigest() for payload in self.parts])
            self.assertEqual([path.name for path in controller.models.lib.iterdir()], [item["id"]])

    def test_upload_checks_split_header_and_separates_disk_from_runtime_fit(self):
        with tempfile.TemporaryDirectory() as temp:
            controller = self.controller(temp)
            controller.new_job("upload", "example", len(self.parts[0]))
            with self.assertRaisesRegex(ValueError, "complete model parts"):
                controller.models.upload("example", io.BytesIO(self.parts[0]), len(self.parts[0]), None, "Example")
            self.assertEqual(controller.models.installed_models(), [])
            self.assertEqual(list(controller.models.lib.iterdir()), [])
            controller.finish("only one shard")
            stats = {"MemAvailable": 12 * GIB, "MemTotal": 32 * GIB}
            sizes = controller.models.resources(6 * GIB, 8192, (stats, 27 * GIB, 7 * GIB))
            self.assertTrue(sizes["disk"]["fits"])
            self.assertEqual(sizes["disk"]["required"], 6 * GIB + DISK_RESERVE)
            self.assertEqual(sizes["ram"]["fit"], "recheck")
            with patch("model_server.library.shutil.disk_usage") as usage:
                usage.return_value.free = CHUNK
                with self.assertRaisesRegex(ValueError, "too little free space"):
                    with controller.models.stage("example", len(self.parts[0])):
                        self.fail("A disk shortage must prevent staging")

    @staticmethod
    def controller(temp):
        root = Path(temp)
        for key in ("admin.key", "client.key", "engine.key"):
            (root / key).write_text("test")
        return Controller(root)
