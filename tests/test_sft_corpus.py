import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from training.sft_corpus import MAX_LINE_BYTES, read_splits


class InstructionCorpusTest(TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.train = folder / "train.jsonl"
        self.heldout = folder / "heldout.jsonl"
        self.write(self.train, "Ｆirst  request")
        self.write(self.heldout, "Second request")

    def write(self, dest, instruction):
        dest.write_text(json.dumps({"instruction": instruction, "response": "label"}) + "\n", encoding="utf-8")

    def test_rejects_leakage_across_split(self):
        self.assertEqual(read_splits(self.train, self.heldout)[1], [("Second request", "label")])
        self.write(self.heldout, "FIRST request")
        with self.assertRaisesRegex(ValueError, "Duplicate normalized instruction in heldout at line 1"):
            read_splits(self.train, self.heldout)

    def test_invalid_records_have_actionable_messages_without_prompt_data(self):
        for row in (b"\n", b"false", b'"bad value"', b'{"instruction":"a","response":42}',
                    b'{"instruction":"a","response":"b","response":"c"}', b"\xff",
                    b'{"instruction":"x","response":"\\udcff"}'):
            with self.subTest(row=row):
                self.train.write_bytes(row)
                with self.assertRaisesRegex(ValueError, "train line 1"):
                    read_splits(self.train, self.heldout)

    def test_refuses_an_oversized_row(self):
        self.train.write_bytes(b" " * (MAX_LINE_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "train line 1 exceeds 16 KiB"):
            read_splits(self.train, self.heldout)
