from email.message import Message
import hashlib
from http.client import IncompleteRead
import io
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch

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


def weight_response(content, size, offset=0, *, advertised_range=None):
    response = io.BytesIO(content)
    response.status = 206 if offset else 200
    response.headers = Message()
    response.headers["Content-Length"] = str(size - offset)
    if offset:
        response.headers["Content-Range"] = advertised_range or f"bytes {offset}-{size - 1}/{size}"
    return response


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

    def test_hub_reads_only_the_verified_prefix_range(self):
        size = 50 * GIB
        limit = hub_import.GGUF_PREFIX_BYTES
        content = b"g" * limit
        with io.BytesIO(content) as answer, patch.object(hub_import, "build_opener") as opener:
            answer.status = 206
            answer.headers = {"Content-Length": str(limit), "Content-Range": f"bytes 0-{limit - 1}/{size}"}
            opener.return_value.open.return_value = answer
            data = hub_import.read_weight_prefix("example/Model", self.commit, "model.gguf", size)
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.get_header("Range"), f"bytes=0-{limit - 1}")
        self.assertEqual(data, content)

    def test_hub_ignoring_range_has_no_body_read(self):
        answer = Mock(status=200, headers={})
        with patch.object(hub_import, "build_opener") as opener:
            opener.return_value.open.return_value.__enter__.return_value = answer
            with self.assertRaisesRegex(hub_import.ImportIssue, "requested GGUF header range"):
                hub_import.read_weight_prefix("example/Model", self.commit, "model.gguf", GIB)
        answer.read.assert_not_called()

    def test_incomplete_http_prefix_is_reported_as_transfer_error(self):
        limit = hub_import.GGUF_PREFIX_BYTES
        with patch.object(hub_import, "build_opener") as opener:
            answer = opener.return_value.open.return_value.__enter__.return_value
            answer.status = 206
            answer.headers = {"Content-Range": f"bytes 0-{limit - 1}/{GIB}"}
            answer.read.side_effect = IncompleteRead(b"")
            with self.assertRaisesRegex(hub_import.ImportIssue, "could not deliver"):
                hub_import.read_weight_prefix("example/Model", self.commit, "model.gguf", GIB)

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

    def test_split_download_resumes_in_a_fresh_controller_and_publishes_atomically(self):
        item, = hub_import.select_variants(self.data)
        saved_part = 37
        first, second = self.parts
        with tempfile.TemporaryDirectory() as temp:
            current = self.controller(temp)
            current.new_job("import", item["id"], item["bytes"])
            with patch.object(hub_import, "open_weight", side_effect=[
                weight_response(first, len(first)), weight_response(second[:saved_part], len(second)),
            ]):
                with self.assertRaisesRegex(ValueError, "before the declared file size"):
                    current.models.download_item(item)
            self.assertEqual(current.models.installed_models(), [])
            self.assertEqual(current.job["done"], len(first) + saved_part)
            pending = current.models.download_cache(item)
            self.assertEqual((pending / Path(self.paths[1]).name).read_bytes(), second[:saved_part])
            self.assertNotEqual(pending, current.models.download_cache({**item, "revision": "2" * 40}))
            current.finish("interrupted")

            restarted = Controller(Path(temp))
            free = DISK_RESERVE + len(second) - saved_part
            with patch.object(hub_import, "read_metadata", return_value=self.data), \
                    patch("model_server.library.shutil.disk_usage") as usage:
                usage.return_value.free = free
                preview, = restarted.models.preview({"source": "hub", "url": item["url"]}, lambda stats: stats["MemTotal"])["variants"]
                self.assertEqual(preview["resume_bytes"], len(first) + saved_part)
                self.assertEqual(preview["disk"]["required"], free)
                self.assertTrue(preview["disk"]["fits"])
                restarted.new_job("import", item["id"], item["bytes"])
                with patch.object(hub_import, "open_weight", return_value=weight_response(second[saved_part:], len(second), saved_part)) as opener:
                    restarted.models.download_item(item)
                opener.assert_called_once_with(item["repo"], self.commit, self.paths[1], offset=saved_part)
            restarted.finish()
            self.assertEqual(restarted.job["done"], item["bytes"])
            stored, = restarted.models.installed_models()
            self.assertEqual(stored["revision"], self.commit)
            self.assertEqual(stored["architecture"], "llama")
            self.assertEqual([part["sha256"] for part in stored["files"]],
                             [hashlib.sha256(payload).hexdigest() for payload in self.parts])
            self.assertEqual([path.name for path in restarted.models.lib.iterdir()], [item["id"]])

    def test_wrong_range_keeps_the_prefix_and_full_response_can_restart_safely(self):
        item = self.one_model()
        entry, = item["files"]
        content = model_bytes()
        offset = 32
        with tempfile.TemporaryDirectory() as temp:
            controller = self.controller(temp)
            pending = self.partial_weight(controller, item, content[:offset])
            bad_range = weight_response(content[offset:], len(content), offset,
                                        advertised_range=f"bytes {offset - 1}-{len(content) - 1}/{len(content)}")
            controller.new_job("import", item["id"], item["bytes"])
            with patch.object(hub_import, "open_weight", return_value=bad_range):
                with self.assertRaisesRegex(hub_import.ImportIssue, "unexpected range"):
                    controller.models.download_item(item)
            controller.finish("unexpected range")
            self.assertEqual(pending.read_bytes(), content[:offset])
            self.assertEqual(controller.models.installed_models(), [])

            controller.new_job("import", item["id"], item["bytes"])
            with patch("model_server.library.shutil.disk_usage") as usage:
                usage.return_value.free = DISK_RESERVE + len(content) - offset
                with patch.object(hub_import, "open_weight", return_value=weight_response(content, len(content))):
                    with self.assertRaisesRegex(hub_import.ImportIssue, "more disk space"):
                        controller.models.download_item(item)
            controller.finish("insufficient disk")
            self.assertEqual(pending.read_bytes(), content[:offset])

            controller.new_job("import", item["id"], item["bytes"])
            with patch.object(hub_import, "open_weight", return_value=weight_response(content, len(content))) as opener:
                controller.models.download_item(item)
            controller.finish()
            opener.assert_called_once_with(item["repo"], self.commit, entry["path"], offset=offset)
            old, = controller.models.lib.glob(".rejected-download-*")
            self.assertEqual(old.read_bytes(), content[:offset])
            self.assertEqual(controller.job["done"], len(content))
            manifest, = controller.models.installed_models()
            self.assertEqual(manifest["id"], item["id"])

    def test_resumed_digest_failure_keeps_corrupt_bytes_out_of_the_library(self):
        item = self.one_model()
        content = model_bytes()
        offset = 32
        with tempfile.TemporaryDirectory() as temp:
            controller = self.controller(temp)
            pending = self.partial_weight(controller, item, b"!" * offset)
            controller.new_job("import", item["id"], item["bytes"])
            with patch.object(hub_import, "open_weight", return_value=weight_response(content[offset:], len(content), offset)):
                with self.assertRaisesRegex(hub_import.ImportIssue, "SHA-256"):
                    controller.models.download_item(item)
            controller.finish("digest")
            rejected, = controller.models.lib.glob(".rejected-download-*")
            self.assertFalse(pending.exists())
            self.assertEqual(rejected.read_bytes(), b"!" * offset + content[offset:])
            self.assertEqual(controller.models.installed_models(), [])

            controller.new_job("import", item["id"], item["bytes"])
            with patch.object(hub_import, "open_weight", return_value=weight_response(content, len(content))) as opener:
                controller.models.download_item(item)
            controller.finish()
            self.assertEqual(opener.call_args.kwargs["offset"], 0)
            self.assertEqual(len(controller.models.installed_models()), 1)

    def one_model(self):
        model, = hub_import.select_variants({**self.data, "siblings": [sibling("Q4_K_M.gguf", model_bytes())]})
        return model

    @staticmethod
    def partial_weight(controller, item, content):
        stage = controller.models.download_cache(item)
        stage.mkdir()
        weight = stage / Path(item["files"][0]["path"]).name
        weight.write_bytes(content)
        return weight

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
