"""Check the Team Memory writer boundary and read-back contract."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_node.manager import ServiceNode
from service_node.team_memory import TeamMemory, note_content


class TeamMemoryTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.node = ServiceNode(Path(directory.name) / "team")
        self.node.initialize(35551)
        self.memory = TeamMemory(self.node)

    def test_note_path_uses_expected_bytes_and_keeps_markdown_indentation(self):
        text, digest, path = note_content("Утверждённая заметка", "    код\r\n")
        self.assertEqual(text, "# Утверждённая заметка\n\n    код\n")
        self.assertEqual(digest, sha256(text.encode()).hexdigest())
        self.assertEqual(path, "approved/" + digest + ".md")
        for title, body in (("", "valid"), ("two\nlines", "valid"), ("valid", "м" * 7000), ("valid", "\x00")):
            with self.subTest(title=title), self.assertRaises(ValueError):
                note_content(title, body)

    def test_publication_uses_local_native_write_and_verifies_readback_after_retry(self):
        self.memory.settings.touch(mode=0o600)
        self.memory.settings.write_text('{"port":35552}')
        title = "Cluster handoff"
        body = "Share the approved result."
        text, digest, path = note_content(title, body)
        native = "---\ntitle: Cluster handoff\ntype: note\n---\n\n" + text
        expected = sha256(native.encode()).hexdigest()
        response = json.dumps({"content": native, "title": title, "file_path": path, "checksum": expected})
        with patch.object(self.node, "compose", side_effect=[ValueError("Existing note"), response]) as compose:
            saved = self.memory.publish(title, body)
        write, read = compose.call_args_list
        self.assertIn("BASIC_MEMORY_READ_ONLY=false", write.args[1])
        self.assertIn("--local", write.args[1])
        self.assertNotIn("--overwrite", write.args[1])
        self.assertEqual(write.kwargs["stdin"], text)
        self.assertEqual(read.args[1][4:], ["tool", "read", path, "--project", "team", "--local", "--json"])
        self.assertEqual(saved["reference"], path)
        self.assertEqual(saved["checksum"], expected)
        self.assertEqual(saved["body_sha256"], digest)
        with patch.object(self.node, "compose", return_value=response.replace(expected, "a" * 64)):
            with self.assertRaisesRegex(ValueError, "could not verify"):
                self.memory.read(path)
        for invalid in ("../private.md", "approved/abc.md", None):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "teamMemoryReferenceInvalid"):
                self.memory.read(invalid)


if __name__ == "__main__":
    unittest.main()
