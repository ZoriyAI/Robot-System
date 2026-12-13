from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

REPO = Path(__file__).resolve().parents[1]
SPEC = spec_from_file_location("release_channel", REPO / ".github/scripts/release_channel.py")
RELEASE = module_from_spec(SPEC)
SPEC.loader.exec_module(RELEASE)


class RegularReleaseTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        (self.root / "docs").mkdir()
        (self.root / "studio.py").write_text("original runtime\n")
        self.commit()
        self.candidate = self.git("rev-parse", "HEAD")
        self.git("tag", "-a", "v0.2.0-rc.1", "-m", "Accepted candidate fixture")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), "-c", "user.email=fixture@example.invalid",
                                        "-c", "user.name=Fixture", *args], timeout=10, text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "Fixture")
        return self.git("rev-parse", "HEAD")

    def acceptance(self, *, failed=False):
        checks = {}
        for name in RELEASE.REQUIRED_CHECKS:
            path = "docs/" + name + ".json"
            content = json.dumps({"candidate": self.candidate, "result": "pass", "workflow": name}).encode()
            (self.root / path).write_bytes(content)
            checks[name] = {"result": "pass", "record": path, "sha256": sha256(content).hexdigest()}
        if failed:
            checks["clean_linux_install"]["result"] = "hold"
        receipt = {"schema": 1, "release": "v0.2.0", "candidate_tag": "v0.2.0-rc.1",
                   "candidate_commit": self.candidate, "checks": checks,
                   "candidate_assets": {"studio_zip_sha256": "a" * 64, "robot_x_iso_sha256": "b" * 64}}
        (self.root / RELEASE.ACCEPTANCE).write_text(json.dumps(receipt))
        return self.commit()

    def test_rc_remains_publishable_without_regular_acceptance(self):
        RELEASE.check_release(self.root, "v0.2.0-rc.2", self.candidate)
        with self.assertRaisesRegex(ValueError, "evidence is absent"):
            RELEASE.check_release(self.root, "v0.2.0", self.candidate)
        for invalid in ("v0.2.0-rc.0", "v0.3.0", "v0.2.0-rc.02"):
            with self.subTest(tag=invalid), self.assertRaises(ValueError):
                RELEASE.channel(invalid)

    def test_regular_release_needs_all_results_and_keeps_the_candidate_runtime(self):
        accepted = self.acceptance()
        RELEASE.check_release(self.root, "v0.2.0", accepted)
        (self.root / "studio.py").write_text("post-candidate service change\n")
        with self.assertRaisesRegex(ValueError, "differs from the accepted candidate"):
            RELEASE.check_release(self.root, "v0.2.0", self.commit())

    def test_evidence_change_cannot_reuse_the_previous_acceptance(self):
        self.acceptance()
        (self.root / "docs/clean_linux_install.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "evidence differs"):
            RELEASE.check_release(self.root, "v0.2.0", self.commit())

    def test_anonymous_distribution_requires_the_matching_public_channel(self):
        for tag, is_prerelease in (("v0.2.0", False), ("v0.2.0-rc.11", True), ("v0.2.0-preview.30", True)):
            with self.subTest(tag=tag):
                metadata = {"tagName": tag, "isDraft": False, "isPrerelease": is_prerelease}
                RELEASE.verify_published_metadata(tag, metadata)
                for change in ({"isDraft": True}, {"isPrerelease": not is_prerelease}, {"tagName": "v0.2.0-rc.10"}):
                    with self.assertRaisesRegex(ValueError, "metadata does not match"):
                        RELEASE.verify_published_metadata(tag, {**metadata, **change})

    def test_unfinished_gui_first_run_blocks_a_regular_release(self):
        with self.assertRaisesRegex(ValueError, "clean_linux_install"):
            RELEASE.check_release(self.root, "v0.2.0", self.acceptance(failed=True))
