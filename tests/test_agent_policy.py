from pathlib import Path
import re
from unittest import TestCase

from robot_agent import ALLOWED, validate_skill


ROOT = Path(__file__).resolve().parents[1]
REVIEWED_OPERATIONS = {
    "camera.status", "camera.set_mode", "drive.status", "drive.safety_status", "drive.plan_to",
}


class AgentPolicyTest(TestCase):
    def test_policy_matches_the_reviewed_allowlist_in_both_languages(self):
        self.assertEqual(ALLOWED, REVIEWED_OPERATIONS)
        for name in ("ROBOT-AGENTS.md", "ROBOT-AGENTS.en.md"):
            with self.subTest(document=name):
                document = (ROOT / "docs" / name).read_text(encoding="utf-8")
                documented = set(re.findall(r"^\| `((?:camera|drive)\.[a-z_]+)` \|", document, re.MULTILINE))
                self.assertEqual(documented, REVIEWED_OPERATIONS)

    def test_model_skill_cannot_move_or_operate_the_stop(self):
        skill = {"name": "drive-test", "version": 1, "description": "Check the operation policy",
                 "device_id": "drive", "arguments": {}}
        for operation in ("drive.move", "drive.emergency_stop", "drive.reset_stop"):
            with self.subTest(operation=operation):
                with self.assertRaisesRegex(ValueError, "allowed simulated operation"):
                    validate_skill({**skill, "operation": operation})
        self.assertEqual(validate_skill({**skill, "operation": "drive.plan_to"})["operation"], "drive.plan_to")
