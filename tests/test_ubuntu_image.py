from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from ubuntu_image import UbuntuImageError, available_image, checked_image, expected_digest, metadata


@skipUnless(shutil.which("gpgv"), "Canonical signatures require gpgv")
class SignedUbuntuTest(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.image = self.root / "ubuntu-24.04-minimal-cloudimg-amd64.img"
        fixture = Path(__file__).with_name("fixtures") / "ubuntu-noble"
        self.manifest, self.signature = metadata(self.image)
        for path in (self.manifest, self.signature):
            shutil.copyfile(fixture / path.name, path)

    def test_canonical_signature_and_expected_file_digest(self):
        self.assertEqual(expected_digest(self.image), "998917f30f02a11770923b651ee0b8526b54096b375981b4b3d1fbf232e59b60")
        self.image.write_bytes(b"different image")
        with self.assertRaises(UbuntuImageError) as exc:
            checked_image(self.image)
        self.assertEqual(exc.exception.code, "image_checksum")

    def test_rejects_a_modified_manifest_before_image_hashing(self):
        self.manifest.write_bytes(self.manifest.read_bytes().replace(b"998917", b"998916"))
        with self.assertRaises(UbuntuImageError) as exc:
            expected_digest(self.image)
        self.assertEqual(exc.exception.code, "image_signature")

    def test_download_selection_ignores_incomplete_jobs(self):
        finished = self.root / "studio-20261211T140000000000Z" / "ubuntu" / self.image.name
        partial = self.root / "studio-20261211T140100000000Z" / "ubuntu" / self.image.name
        for image in (finished, partial):
            image.parent.mkdir(parents=True)
            image.write_bytes(b"test fixture")
        self.assertEqual(available_image(self.image, self.root), self.image)
        finished.with_name("verified.sha256").write_text("selection marker\n")
        self.assertEqual(available_image(self.image, self.root), finished)
