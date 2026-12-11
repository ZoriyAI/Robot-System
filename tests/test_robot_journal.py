from pathlib import Path
import tempfile
from unittest import TestCase

from robot_journal import (
    CHECKLIST_VERSION, DONE, LEGACY_STATE_BYTES, NOTE, STATE_BYTES, TASK, import_checklist, load_records, record,
)


class JournalUpgradeTest(TestCase):
    def test_import_preserves_legacy_bytes_and_assigns_new_task_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            original = folder / "old.img"
            instructions = folder / "updated.md"
            copy = folder / "new.img"
            original.write_bytes(b"".join([
                record(1, TASK, b"Original task"), record(2, DONE, b"1"), record(3, NOTE, b"Original note"),
            ]).ljust(LEGACY_STATE_BYTES, b"\0"))
            before = original.read_bytes()
            instructions.write_text("- [x] Check version\n")
            version = import_checklist(original, instructions, copy)
            self.assertEqual(original.read_bytes(), before)
            self.assertEqual(copy.stat().st_size, STATE_BYTES)
            self.assertEqual(copy.read_bytes()[:3 * 512], before[:3 * 512])
            self.assertEqual([(kind, payload) for kind, payload, _ in load_records(copy)][3:],
                             [(CHECKLIST_VERSION, version.encode()), (TASK, b"Check version"), (DONE, b"5")])
            with self.assertRaisesRegex(ValueError, "already recorded"):
                import_checklist(copy, instructions, folder / "duplicate.img")

    def test_import_rejects_corrupt_source_without_writing_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            original = folder / "broken.img"
            instructions = folder / "updated.md"
            destination = folder / "new.img"
            corrupted = record(1, NOTE, b"Original note")
            corrupted[24] ^= 1
            original.write_bytes(corrupted.ljust(LEGACY_STATE_BYTES, b"\0"))
            instructions.write_text("- [ ] Inspect journal\n")
            with self.assertRaisesRegex(ValueError, "failed validation"):
                import_checklist(original, instructions, destination)
            self.assertFalse(destination.exists())
