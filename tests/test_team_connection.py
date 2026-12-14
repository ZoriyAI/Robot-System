"""Check the read-only Team MCP preflight and sanitized result."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_node.agent_node import agent_action
from service_node.team_connection import check_team_connection
from service_node.manager import QueueUnavailable


TASK = "483a56ac-75ce-4a2b-b539-9db20f1a4eb9"
ROLE = "worker-qa"
SETTINGS = {"role": ROLE, "team_url": "http://127.0.0.1:31492", "worker_token": "worker-for-test",
            "viewer_token": "viewer-for-test", "project": "robot-service-0123456789ab"}
PROFILE = {"project": "cluster", "role": "reviewer", "profile_revision": 3, "profile_sha256": "c" * 64}


def approved(markdown):
    return {**PROFILE, "sha256": sha256(markdown.encode()).hexdigest(), "markdown": markdown}


INSTRUCTIONS = approved("Private profile policy")
SKILL = {**approved("Private skill text"), "name": "robot-system-agent", "revision": 1}


def catalog(endpoint, token, **options):
    viewer = endpoint.endswith("/viewer")
    assert token == SETTINGS["viewer_token" if viewer else "worker_token"]
    if viewer:
        return {"items_read", "cluster_instructions", "skills_list", "skills_read", "team_attempt_read"}
    return {"items_read", "advance", "team_attempt_submit"}


def call(endpoint, token, name, args, **options):
    if name == "items_read":
        if args == {"select": "get", "itemId": TASK}:
            return {"ok": True, "data": {"id": TASK, "description": "Private task content"}}
        if args == {"select": "list", "limit": 1}:
            return {"ok": True, "data": {"items": []}}
    if not endpoint.endswith("/viewer"):
        raise AssertionError("Profile calls must use the viewer token.")
    if name == "cluster_instructions":
        return INSTRUCTIONS
    if name == "skills_list":
        return {**PROFILE, "skills": [{key: SKILL[key] for key in ("name", "revision", "sha256")}]}
    if name == "skills_read":
        assert args == {"name": SKILL["name"], "revision": SKILL["revision"]}
        return SKILL
    raise AssertionError(f"Unexpected tool {name}")


class TeamConnectionTests(unittest.TestCase):
    @patch("service_node.team_connection.tool_names", side_effect=catalog)
    @patch("service_node.team_connection.team_call", side_effect=call)
    def test_exact_task_and_skill_proof_excludes_sensitive_returned_content(self, invoke, tools):
        response = check_team_connection(SETTINGS, TASK)
        self.assertTrue(response["ready"])
        self.assertEqual(response["task_id"], TASK)
        self.assertTrue(response["advertised"]["receipts"])
        self.assertFalse(response["advertised"]["memory"])
        self.assertEqual(response["profile"]["verified_skill"]["sha256"], SKILL["sha256"])
        self.assertEqual(tools.call_count, 2)
        self.assertEqual(invoke.call_count, 5)
        self.assertNotIn("Private", str(response))
        self.assertNotIn("token", str(response))

    @patch("service_node.team_connection.tool_names", side_effect=catalog)
    def test_forbidden_advertised_tool_prevents_viewer_calls(self, tools):
        tools.side_effect = (catalog("/worker-qa", SETTINGS["worker_token"]),
                             {*catalog("/viewer", SETTINGS["viewer_token"]), "unknown_mutation"})
        with patch("service_node.team_connection.team_call", side_effect=call) as invoke:
            result = check_team_connection(SETTINGS, TASK)
        self.assertFalse(result["ready"])
        self.assertEqual(result["roles"][1]["catalog"], "wrong_scope")
        self.assertEqual(result["profile"]["instructions"], "skipped")
        self.assertEqual(invoke.call_count, 1)

    @patch("service_node.team_connection.tool_names", side_effect=catalog)
    def test_denied_route_and_bad_skill_bytes_have_distinct_outcomes(self, tools):
        def different_skill(*args, **options):
            return {**SKILL, "markdown": "changed"} if args[2] == "skills_read" else call(*args, **options)

        tools.side_effect = (ValueError("agentNodeCredential"), catalog("/viewer", SETTINGS["viewer_token"]))
        with patch("service_node.team_connection.team_call", side_effect=different_skill):
            result = check_team_connection(SETTINGS, TASK)
        self.assertFalse(result["ready"])
        self.assertEqual(result["roles"][0]["catalog"], "denied")
        self.assertEqual(result["profile"]["instructions"], "verified")
        self.assertEqual(result["profile"]["skill"], "invalid")
        self.assertNotIn("verified_skill", result["profile"])

    @patch("service_node.team_connection.tool_names", side_effect=catalog)
    def test_missing_exact_task_is_not_a_verified_queue_read(self, tools):
        def no_task(*args, **options):
            if args[2] == "items_read":
                raise ValueError("agentNodeTeam")
            return call(*args, **options)

        with patch("service_node.team_connection.team_call", side_effect=no_task):
            result = check_team_connection(SETTINGS, TASK)
        self.assertFalse(result["ready"])
        self.assertTrue(all(entry["queue"] == "task_unverified" for entry in result["roles"]))
        tools.reset_mock()
        with self.assertRaisesRegex(ValueError, "teamCheckTaskId"):
            check_team_connection(SETTINGS, "partial")
        tools.assert_not_called()

    def test_team_check_needs_no_main_or_saved_worker_and_writes_nothing(self):
        with TemporaryDirectory() as directory:
            state = Path(directory) / "absent-state"
            with patch("service_node.agent_node.normalize_team", return_value=SETTINGS), \
                    patch("service_node.team_connection.tool_names", side_effect=QueueUnavailable("timeout")):
                result = agent_action(state, {"role": ROLE, "action": "team-check"})
            self.assertFalse(result["ready"])
            self.assertTrue(all(entry["catalog"] == "unavailable" for entry in result["roles"]))
            self.assertFalse(state.exists())


if __name__ == "__main__":
    unittest.main()
