import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from qemu_firmware import installed_firmware, require_firmware


class QemuFirmwareTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.share = self.root / "package,share"
        self.enterContext(patch("qemu_firmware.SYSTEM_SHARE", self.share))

    def add_pair(self, folder, extension):
        directory = self.share / folder
        directory.mkdir(parents=True, exist_ok=True)
        code = directory / f"OVMF_CODE_4M.{extension}"
        variables = directory / f"OVMF_VARS_4M.{extension}"
        code.write_bytes(b"read-only firmware")
        variables.write_bytes(b"original template")
        return code, variables

    def test_raw_pair_retains_precedence_when_both_are_installed(self):
        self.add_pair("edk2/ovmf", "qcow2")
        code, variables = self.add_pair("OVMF", "fd")
        firmware = require_firmware()
        self.assertEqual((firmware.code, firmware.variables, firmware.format), (code, variables, "raw"))

    def test_fedora_pair_copies_vars_and_makes_code_read_only(self):
        code, variables = self.add_pair("edk2/ovmf", "qcow2")
        run = self.root / "guest"
        run.mkdir()
        arguments = require_firmware().drives(run)
        self.assertEqual(arguments, ["-drive", "if=pflash,format=qcow2,readonly=on,file=" + str(code).replace(",", ",,"),
                                     "-drive", "if=pflash,format=qcow2,file=vars.qcow2"])
        copied = run / "vars.qcow2"
        self.assertEqual(copied.read_bytes(), variables.read_bytes())
        copied.write_bytes(b"guest variables")
        self.assertEqual(variables.read_bytes(), b"original template")

    def test_incomplete_or_enrolled_pair_is_rejected(self):
        ubuntu = self.share / "OVMF"
        fedora = self.share / "edk2/ovmf"
        ubuntu.mkdir(parents=True)
        fedora.mkdir(parents=True)
        for entry in (ubuntu / "OVMF_CODE_4M.fd", fedora / "OVMF_VARS_4M.qcow2", fedora / "OVMF_CODE_4M.secboot.qcow2"):
            entry.touch()
        self.assertIsNone(installed_firmware())
        with self.assertRaisesRegex(FileNotFoundError, "matching 4 MiB OVMF"):
            require_firmware()
