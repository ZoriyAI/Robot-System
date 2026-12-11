from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import Mock

from robot_journal import (
    CHECKLIST_VERSION, CURRENT_MAGIC, DONE, FORMAT_SECTOR, LEGACY_STATE_BYTES, NOTE, RECORD_BYTES, SESSION,
    STATE_BYTES, TASK, compact_disk, import_checklist, load_records, parse_records, record, write_disk,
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
            self.assertEqual(copy.read_bytes()[:8], CURRENT_MAGIC)
            self.assertEqual([(kind, payload) for kind, payload, _ in load_records(copy)][:3],
                             [(TASK, b"Original task"), (DONE, b"1"), (NOTE, b"Original note")])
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

    def test_partial_first_copy_at_every_offset(self):
        with tempfile.TemporaryDirectory() as directory:
            disk = Path(directory) / "state.img"
            write_disk(disk, [record(1, NOTE, b"Keep this note")])
            tail = record(2, NOTE, b"Interrupted note", magic=CURRENT_MAGIC)
            for count in range(RECORD_BYTES):
                with self.subTest(bytes_written=count):
                    candidate = tail[:count] + b"\xff" * (RECORD_BYTES - count)
                    with disk.open("r+b") as stream:
                        stream.seek(3 * RECORD_BYTES)
                        stream.write(candidate)
                    observed = [(kind, payload) for kind, payload, _ in load_records(disk)]
                    self.assertEqual(observed, [(NOTE, b"Keep this note")])

    def test_a_valid_mirror_preserves_data_and_a_middle_gap_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            disk = Path(directory) / "state.img"
            write_disk(disk, [record(1, NOTE, b"first"), record(2, NOTE, b"second")])
            with disk.open("r+b") as stream:
                stream.seek(RECORD_BYTES)
                stream.write(bytes(RECORD_BYTES))
            self.assertEqual([payload for _, payload, _ in load_records(disk)], [b"first", b"second"])
            with disk.open("r+b") as stream:
                stream.seek(2 * RECORD_BYTES)
                stream.write(bytes(RECORD_BYTES))
            with self.assertRaisesRegex(ValueError, "after a blank or interrupted slot"):
                load_records(disk)

    def test_compaction_keeps_active_state_and_original_history(self):
        with tempfile.TemporaryDirectory() as directory:
            disk = Path(directory) / "state.img"
            target = disk.with_name("snapshot.img")
            items = [(TASK, b"Old task"), (DONE, b"1"), (NOTE, b"Old note"), (TASK, b"Active task"),
                     (SESSION, b"Prior session"), (NOTE, b"Recent note"), (SESSION, b"Current session"),
                     (CHECKLIST_VERSION, b"Current revision")]
            write_disk(disk, [record(i, kind, data) for i, (kind, data) in enumerate(items, 1)])
            before = disk.read_bytes()
            summary = compact_disk(disk, target, 1)
            self.assertEqual(summary["active_task_ids"], {"4": 1})
            self.assertEqual(summary["source_records"], 8)
            self.assertEqual(summary["snapshot_records"], 4)
            self.assertEqual([(kind, data) for kind, data, _ in load_records(target)],
                             [items[i] for i in (3, 5, 6, 7)])
            self.assertEqual(disk.read_bytes(), before)

    def test_mirror_faults_at_each_byte_boundary(self):
        data = bytearray(STATE_BYTES)
        data[:RECORD_BYTES] = FORMAT_SECTOR
        complete = record(1, NOTE, b"Committed event", magic=CURRENT_MAGIC)
        copies = slice(RECORD_BYTES, 3 * RECORD_BYTES)
        for count in range(RECORD_BYTES):
            torn_copy = complete[:count] + b"\xff" * (RECORD_BYTES - count)
            for pair in (complete + torn_copy, torn_copy + complete):
                with self.subTest(bytes_written=count, primary_intact=pair[:RECORD_BYTES] == complete):
                    data[copies] = pair
                    self.assertEqual([payload for _, payload, _ in parse_records(data)], [b"Committed event"])
            data[copies] = torn_copy + torn_copy
            with self.subTest(bytes_written=count, both_torn=True):
                with self.assertRaisesRegex(ValueError, "failed validation"):
                    parse_records(data)

    def test_two_checksum_valid_but_conflicting_copies_are_rejected(self):
        original = record(1, NOTE, b"Original", magic=CURRENT_MAGIC)
        different = record(1, NOTE, b"Different", magic=CURRENT_MAGIC)
        disk = (FORMAT_SECTOR + original + different).ljust(STATE_BYTES, b"\0")
        with self.assertRaisesRegex(ValueError, "conflicting copies"):
            parse_records(disk)

    def test_compaction_aborts_before_writing_if_source_changed(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            disk = folder / "state.img"
            output = folder / "snapshot.img"
            write_disk(disk, [record(1, NOTE, b"First read")])
            initial = disk.read_bytes()
            source = Mock()
            source.read_bytes.side_effect = [initial, initial[:-1] + b"\xff"]
            with self.assertRaisesRegex(ValueError, "source changed"):
                compact_disk(source, output, 1)
            self.assertFalse(output.exists())
