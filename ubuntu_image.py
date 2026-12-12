"""Verify and locate Canonical Ubuntu cloud image downloads."""

from hashlib import file_digest
from pathlib import Path
import re
import subprocess


METADATA_NAMES = ("SHA256SUMS", "SHA256SUMS.gpg")
VMWARE_IMAGE = "noble-server-cloudimg-amd64.img"
MAX_METADATA_BYTES = 256 * 1024
KEYRING = Path(__file__).resolve().parent / "keys" / "ubuntu-cloud-image.gpg"
SIGNER = "D2EB44626FDDC30B513D5BB71A5D6C4C7DB87C81"
DIGEST_LINE = re.compile(r"([0-9a-f]{64}) [ *](.+)")


class UbuntuImageError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def metadata(image):
    return tuple(image.with_name(name) for name in METADATA_NAMES)


def expected_digest(image):
    manifest, signature = metadata(image)
    if not all(path.is_file() for path in (manifest, signature)):
        raise UbuntuImageError("image_manifest", "Put Canonical's SHA256SUMS and SHA256SUMS.gpg next to the image.")
    with manifest.open("rb") as source:
        signed_bytes = source.read(MAX_METADATA_BYTES + 1)
    if not signed_bytes or len(signed_bytes) > MAX_METADATA_BYTES or signature.stat().st_size > MAX_METADATA_BYTES:
        raise UbuntuImageError("image_signature", "The Ubuntu checksum metadata has an unsupported size.")
    try:
        verdict = subprocess.run(["gpgv", "--status-fd", "1", "--keyring", str(KEYRING), str(signature), "-"],
                                 input=signed_bytes, capture_output=True, timeout=15)
    except FileNotFoundError as error:
        raise UbuntuImageError("tools", "Install gpgv to verify the Ubuntu image signature.") from error
    except (OSError, subprocess.TimeoutExpired) as error:
        raise UbuntuImageError("image_signature", "The Ubuntu checksum signature could not be checked.") from error
    valid_signers = re.findall(rb"^\[GNUPG:\] VALIDSIG ([0-9A-F]+) ", verdict.stdout, re.M)
    if verdict.returncode or valid_signers != [SIGNER.encode("ascii")]:
        raise UbuntuImageError("image_signature", "The Ubuntu checksum manifest needs Canonical's expected signature.")
    signed_lines = signed_bytes.decode("utf-8").splitlines()
    matches = [row[1] for line in signed_lines if (row := DIGEST_LINE.fullmatch(line)) and row[2] == image.name]
    if len(matches) != 1:
        raise UbuntuImageError("image_manifest", "The signed Ubuntu checksum list must name this image exactly once.")
    return matches[0]


def checked_image(image):
    expected = expected_digest(image)
    with image.open("rb") as source:
        actual = file_digest(source, "sha256").hexdigest()
    if actual != expected:
        raise UbuntuImageError("image_checksum", "Ubuntu image SHA-256 differs from the signed checksum list.")
    return actual


def available_image(default, runs):
    """Reuse the most recent completed Studio download or the default path."""
    downloads = runs.glob(f"studio-*/ubuntu/{default.name}")
    for image in sorted(downloads, reverse=True):
        if image.is_file() and image.with_name("verified.sha256").is_file():
            return image
    return default
