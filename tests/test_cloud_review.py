"""Check the narrow gateway route and native access boundary for outside review."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import UUID

from model_server.team_mcp_node import load_settings
from service_node.cloud_review import read_cloud_task
from service_node.manager import CLOUD_REVIEW_ROLE, ServiceNode, cloud_review_tag


PROFILE = Path(__file__).absolute().parents[1] / "examples" / "cloud-review-profile"
TASK_ID = "7b22d858-a2cf-44af-91b5-94664194b3cb"


class CloudReviewTests(unittest.TestCase):
    def setUp(self):
        holding = TemporaryDirectory()
        self.addCleanup(holding.cleanup)
        self.root = Path(holding.name)
        self.node = ServiceNode(self.root / "queue")
        self.config = self.node.initialize(34016, share_attempts=True)
        self.project = self.config["project"]
        self.marker = cloud_review_tag(self.project)
        self.item = {"id": TASK_ID, "type": "task", "title": "Check public docs", "description": "One public source.",
                     "tags": [self.project, self.marker], "version": 5, "rootId": "internal-root"}
        self.gateway = self.root / "gateway"
        self.gateway.touch()
        jwks = self.root / "issuer.json"
        jwks.write_text('{"keys":[{"kty":"RSA","n":"fixture","e":"AQAB"}]}')
        self.settings = {"gateway_binary": str(self.gateway), "service_state": "queue",
                         "issuer": "https://issuer.example", "audience": "test", "jwks": "issuer.json",
                         "listen_port": 34017, "cloud_profile": str(PROFILE), "roles": [CLOUD_REVIEW_ROLE]}

    def load_gateway(self):
        path = self.root / "team.json"
        path.write_text(json.dumps(self.settings))
        with patch("model_server.team_mcp_node.checked_gateway", return_value=self.gateway):
            return load_settings(path)[1:]

    def enable(self):
        with patch.object(self.node, "compose", return_value=""):
            return self.node.enable_cloud_review()

    def test_cloud_role_has_one_project_marker_and_fenced_catalog(self):
        with self.assertRaisesRegex(ValueError, "registered"):
            self.load_gateway()
        with patch.object(self.node, "compose", return_value="running"):
            with self.assertRaisesRegex(ValueError, "cloudReviewStopQueue"):
                self.node.enable_cloud_review()
        self.enable()
        _, _, registered = self.node.authorization_roles(self.config)
        self.assertTrue(registered)
        grant = next(entry for entry in self.node.read_authorization()["tokens"] if entry["id"] == CLOUD_REVIEW_ROLE)
        self.assertEqual(grant["scope"], {"tags_include": [self.marker]})
        self.assertEqual(grant["capabilities"], ["read"])
        config, report = self.load_gateway()
        self.assertEqual(list(report["endpoints"]), [CLOUD_REVIEW_ROLE])
        self.assertEqual(report["cloud_review_profile"]["role"], CLOUD_REVIEW_ROLE)
        self.assertNotIn("attempt_sharing", report)
        route = config["routes"][0]
        self.assertEqual([target["name"] for target in route["backends"][0]["mcp"]["targets"]], ["profile"])
        rule = route["policies"]["mcpAuthorization"]["rules"][0]
        self.assertTrue(all(name not in rule for name in ("items_read", "advance", "notes_read", "team_attempt", "github", "bm_")))
        self.assertIn('"cloud_task_read"', rule)

    def test_setting_up_a_worker_keeps_the_cloud_grant(self):
        self.enable()
        key = self.node.read_key(CLOUD_REVIEW_ROLE)
        with patch.object(self.node, "compose", return_value=""):
            self.node.register_worker("worker-qa")
        self.assertTrue(self.node.authorization_roles(self.config)[2])
        self.assertEqual(self.node.read_key(CLOUD_REVIEW_ROLE), key)

    def test_task_bound_route_checks_arguments_in_the_http_authorization_layer(self):
        self.enable()
        self.settings["require_cloud_task_claim"] = True
        config, report = self.load_gateway()
        self.assertTrue(report["cloud_task_claim_required"])
        policies = config["routes"][0]["policies"]
        self.assertIn("mcp.tool.arguments.task_id == jwt.task_id", policies["authorization"]["rules"][0])
        self.assertIn("has(jwt.exp)", policies["authorization"]["rules"][0])
        self.assertNotIn("mcp.tool.arguments", " ".join(policies["mcpAuthorization"]["rules"]))
        self.settings["require_cloud_task_claim"] = False
        _, relaxed = self.load_gateway()
        self.assertFalse(relaxed["cloud_task_claim_required"])
        with patch.object(self.node, "task_operation", return_value=self.item):
            self.assertEqual(self.node.cloud_visibility(TASK_ID)["token_claims"],
                             {"project": self.project, "role": CLOUD_REVIEW_ROLE, "sub": CLOUD_REVIEW_ROLE, "task_id": TASK_ID})

    def test_review_proposals_need_a_native_scoped_key_and_task_bound_route(self):
        self.enable()
        self.settings["allow_cloud_review_proposals"] = True
        self.settings["require_cloud_task_claim"] = True
        with self.assertRaisesRegex(ValueError, "scoped Service Node grant"):
            self.load_gateway()
        with patch.object(self.node, "compose", return_value=""):
            self.node.enable_cloud_proposals()
        config, report = self.load_gateway()
        self.assertTrue(report["cloud_review_proposals"])
        rules = config["routes"][0]["policies"]
        self.assertIn('"cloud_review_submit"', rules["authorization"]["rules"][0])
        self.assertIn('"cloud_review_submit"', rules["mcpAuthorization"]["rules"][0])
        self.assertNotIn("notes_write", str(rules))
        self.settings["require_cloud_task_claim"] = False
        with self.assertRaisesRegex(ValueError, "task-bound route"):
            self.load_gateway()

    def test_signed_submission_policy_gates_writes_and_keeps_read_access_separate(self):
        self.enable()
        self.settings["require_cloud_task_claim"] = True
        self.settings["require_cloud_submission_claim"] = True
        with self.assertRaisesRegex(ValueError, "enabled outside proposal route"):
            self.load_gateway()
        with patch.object(self.node, "compose", return_value=""):
            self.node.enable_cloud_proposals()
        self.settings["allow_cloud_review_proposals"] = True
        self.settings["require_cloud_submission_claim"] = "true"
        with self.assertRaisesRegex(ValueError, "enabled outside proposal route"):
            self.load_gateway()
        self.settings["require_cloud_submission_claim"] = True
        config, report = self.load_gateway()
        self.assertTrue(report["cloud_submission_claim_required"])
        rules = config["routes"][0]["policies"]
        self.assertIn('mcp.tool.name != "cloud_review_submit" ||', rules["authorization"]["rules"][0])
        self.assertIn("mcp.tool.arguments.submission_id == jwt.submission_id", rules["authorization"]["rules"][0])
        self.assertNotIn("submission_id", str(rules["mcpAuthorization"]))

    def test_operator_prepares_only_an_approved_task_and_a_fresh_report_id(self):
        self.enable()
        with patch.object(self.node, "visibility_item", return_value=self.item):
            with self.assertRaisesRegex(ValueError, "cloudSubmissionUnavailable"):
                self.node.cloud_visibility(TASK_ID, prepare_submission=True)
            with patch.object(self.node, "compose", return_value=""):
                self.node.enable_cloud_proposals()
            claims = self.node.cloud_visibility(TASK_ID, prepare_submission=True)["token_claims"]
            second = self.node.cloud_visibility(TASK_ID, prepare_submission=True)["token_claims"]
            self.assertEqual(UUID(claims["submission_id"]).version, 4)
            self.assertNotEqual(claims["submission_id"], second["submission_id"])
            self.assertEqual(claims["task_id"], TASK_ID)
            self.assertNotIn("submission_id", self.node.cloud_visibility(TASK_ID)["token_claims"])
        with patch.object(self.node, "visibility_item", return_value={**self.item, "tags":[self.project]}):
            with self.assertRaisesRegex(ValueError, "cloudSubmissionUnavailable"):
                self.node.cloud_visibility(TASK_ID, prepare_submission=True)

    def test_projection_excludes_internal_data_and_refuses_unmarked_tasks(self):
        with patch.object(self.node, "task_operation", return_value=self.item) as invoke:
            preview = read_cloud_task(self.node, TASK_ID)
        invoke.assert_called_once_with(self.node.load(), CLOUD_REVIEW_ROLE, "items_read", {"select": "get", "itemId": TASK_ID})
        value = {"task_id": TASK_ID, "title": self.item["title"], "description": self.item["description"]}
        digest = sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(preview, {**value, "sha256": digest})
        with patch.object(self.node, "task_operation", return_value={**self.item, "tags":[self.project]}):
            with self.assertRaisesRegex(ValueError, "cloudReviewTaskUnreadable"):
                read_cloud_task(self.node, TASK_ID)

    def test_visibility_defaults_private_and_checks_the_version_before_withdrawal(self):
        self.enable()
        before = {**self.item, "tags": [self.project, "ordinary", self.marker]}
        after = {**before, "tags": [self.project, "ordinary"], "version": 6}
        with patch.object(self.node, "task_operation", side_effect=[before, {"results": [{"id": TASK_ID, "ok": True}]}, after]) as invoke:
            self.assertFalse(self.node.cloud_visibility(TASK_ID, withdraw=True)["cloud_review"])
        write = invoke.call_args_list[1].args
        self.assertEqual(write[1:3], ("operator", "items_write"))
        self.assertEqual(write[3]["ops"], [{"op": "update", "id": TASK_ID, "expectedVersion": 5,
                                           "tags": [self.project, "ordinary"]}])
        with patch.object(self.node, "create_item", return_value={"id": TASK_ID}) as created, \
                patch.object(self.node, "visibility_item", return_value=after):
            result = self.node.create_task("Ordinary task", "Keep it with the team.", TASK_ID)
        self.assertEqual(created.call_args.args[1]["tags"], [self.project])
        self.assertFalse(result["cloud_review"])


if __name__ == "__main__":
    unittest.main()
