"""Verify signed manifests and reject tampered image/checksum pairs."""
import hashlib
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import vm_smoke


class ImagePinTest(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.image = self.root / "fixture.img"
        self.image.write_bytes(b"fixture")
        self.manifest = self.root / "SHA256SUMS"
        self.digest = hashlib.sha256(self.image.read_bytes()).hexdigest()
        self.manifest.write_text(f"{self.digest} *{self.image.name}\n")

    def test_unsigned_unknown_image_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsigned"):
            vm_smoke.checked_image(self.image)

    def test_pinned_legacy_only_and_no_invalid_signature_fallback(self):
        with patch.dict(vm_smoke.LEGACY_IMAGE_PINS, {self.image.name: self.digest}, clear=True):
            self.assertEqual(vm_smoke.checked_image(self.image), self.digest)
            signature = self.root / "SHA256SUMS.gpg"
            signature.write_bytes(b"corrupt signature")
            with patch.object(vm_smoke, "verify_cloud_manifest", side_effect=ValueError("Invalid signature")):
                with self.assertRaisesRegex(ValueError, "Invalid signature"):
                    vm_smoke.checked_image(self.image)
            signature.unlink()
            self.image.write_bytes(b"tampered")
            self.manifest.write_text(f"{hashlib.sha256(self.image.read_bytes()).hexdigest()} *{self.image.name}\n")
            with self.assertRaisesRegex(ValueError, "Unsigned"):
                vm_smoke.checked_image(self.image)

    def test_duplicate_image_entries_rejected(self):
        with self.manifest.open("a") as stream:
            stream.write(self.manifest.read_text())
        with self.assertRaisesRegex(ValueError, "exactly one"):
            vm_smoke.checked_image(self.image)


@skipUnless(shutil.which("gpg") and shutil.which("gpgv"), "GnuPG tools required")
class SignedImageTest(TestCase):
    def test_real_signature_and_tamper_detection(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            home = root / "signing"
            home.mkdir(mode=0o700)
            def gpg(*args):
                return subprocess.run(["gpg", "--homedir", str(home), "--batch", *args],
                                      check=True, capture_output=True, timeout=20).stdout
            gpg("--pinentry-mode", "loopback", "--passphrase", "", "--quick-generate-key",
                "Robot-System test <fixture@example.invalid>", "ed25519", "sign", "0")
            fingerprint = next(line.split(":")[9] for line in
                               gpg("--with-colons", "--list-keys").decode().splitlines()
                               if line.startswith("fpr:"))
            keyring = root / "fixture.gpg"
            keyring.write_bytes(gpg("--export"))
            image = root / "test.img"
            image.write_bytes(b"original")
            manifest = root / "SHA256SUMS"
            digest = hashlib.sha256(image.read_bytes()).hexdigest()
            manifest.write_text(f"{digest} *{image.name}\n")
            gpg("--detach-sign", "--output", str(root / "SHA256SUMS.gpg"), str(manifest))
            with patch.object(vm_smoke, "CLOUD_IMAGE_KEYRING", keyring):
                # A valid signature from an unapproved key is not enough.
                with self.assertRaisesRegex(ValueError, "unexpected signing key"):
                    vm_smoke.checked_image(image)
                with patch.object(vm_smoke, "CLOUD_IMAGE_SIGNING_FPR", fingerprint):
                    self.assertEqual(vm_smoke.checked_image(image), digest)
                    image.write_bytes(b"changed")
                    with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                        vm_smoke.checked_image(image)
                    manifest.write_text(f"{hashlib.sha256(image.read_bytes()).hexdigest()} *{image.name}\n")
                    with self.assertRaisesRegex(ValueError, "Invalid Ubuntu"):
                        vm_smoke.checked_image(image)
