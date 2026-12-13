"""The managed catalog can add a skill while preserving a local profile."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from model_server.mcp_profile import MCPProfile
from studio_mcp import INSTRUCTIONS, PROJECT, QUEUE_INSTRUCTIONS, ROLE, ROOT, TEAM_INSTRUCTIONS, StudioMCPNode


class StudioProfileUpgradeTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.studio = StudioMCPNode(self.root, None)

    def install_legacy(self, instructions):
        profile = self.root / "profile"
        skill_folder = profile / "skills" / "robot-system-main"
        profile.mkdir(mode=0o700)
        skill_folder.mkdir(parents=True)
        (profile / "AGENTS.md").write_text(instructions)
        body = (ROOT / ".opencode/skills/robot-system-main/SKILL.md").read_bytes()
        (skill_folder / "SKILL.md").write_bytes(body)
        manifest = {"schema_version": 1, "project": PROJECT, "role": ROLE, "revision": 1,
                    "instructions_sha256": sha256(instructions.encode()).hexdigest(),
                    "skills": [{"name": "robot-system-main", "revision": 1, "sha256": sha256(body).hexdigest()}]}
        (profile / "manifest.json").write_text(json.dumps(manifest))
        return profile

    def test_old_default_is_preserved_and_upgrades_to_the_review_catalog(self):
        old = self.install_legacy(INSTRUCTIONS)
        manifest = (old / "manifest.json").read_bytes()
        new = MCPProfile.load(self.studio.profile())
        self.assertEqual(new.revision, 4)
        self.assertEqual({skill.name for skill in new.skills}, {"robot-system-agent", "robot-system-main", "team-memory", "github-review"})
        self.assertEqual((old / "manifest.json").read_bytes(), manifest)
        self.assertEqual(self.studio.profile(), self.root / "profile-r4")

    def test_local_custom_profile_remains_active(self):
        old = self.install_legacy("Keep the locally approved project scope.\n")
        self.assertEqual(self.studio.profile(), old)
        self.assertFalse((self.root / "profile-r4").exists())

    def test_approved_local_revision_two_is_preserved(self):
        instructions = QUEUE_INSTRUCTIONS + "Use a project-specific workflow.\n"
        with patch("studio_mcp.PROFILE_REVISION", 2), patch("studio_mcp.PROFILE_SKILLS",
                ("robot-system-main", "robot-system-agent")), patch("studio_mcp.REVIEW_INSTRUCTIONS", instructions):
            previous = self.studio.profile()
        self.assertEqual(self.studio.profile(), previous)
        self.assertFalse((self.root / "profile-r4").exists())

    def test_preserve_custom_revision_three_and_upgrade_matching_default(self):
        for suffix in ("", "Local instructions remain in place.\n"):
            with self.subTest(customized=bool(suffix)), TemporaryDirectory() as temp:
                node = StudioMCPNode(Path(temp), None)
                with patch("studio_mcp.PROFILE_REVISION", 3), patch("studio_mcp.PROFILE_SKILLS",
                        ("robot-system-main", "robot-system-agent", "team-memory")), patch(
                        "studio_mcp.REVIEW_INSTRUCTIONS", TEAM_INSTRUCTIONS + suffix):
                    previous = node.profile()
                expected = previous if suffix else node.root / "profile-r4"
                manifest = (previous / "manifest.json").read_bytes()
                self.assertEqual(node.profile(), expected)
                self.assertEqual((previous / "manifest.json").read_bytes(), manifest)

    def test_damaged_legacy_manifest_does_not_silently_upgrade(self):
        old = self.install_legacy(INSTRUCTIONS)
        (old / "AGENTS.md").write_text("This does not match the signed-off profile.\n")
        with self.assertRaises(ValueError):
            self.studio.profile()


if __name__ == "__main__":
    unittest.main()
