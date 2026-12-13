from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from model_server.bot_node import REQUIRED_ROLE_FILES, copy_role_files


class BotRolePreservationTest(unittest.TestCase):
    def test_reinstall_retains_exact_instruction_bytes(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old", root / "new"
            for relative in REQUIRED_ROLE_FILES:
                for profile in (old, new):
                    (profile / relative).parent.mkdir(parents=True, exist_ok=True)
                (old / relative).write_bytes(b"Role: cluster support.\r\n")
                (new / relative).write_bytes(b"Release defaults.\n")
            receipts = copy_role_files(old, new)
            self.assertEqual(set(receipts), REQUIRED_ROLE_FILES)
            for relative in REQUIRED_ROLE_FILES:
                self.assertEqual((new / relative).read_bytes(), (old / relative).read_bytes())
                self.assertEqual(receipts[relative], sha256((old / relative).read_bytes()).hexdigest())
