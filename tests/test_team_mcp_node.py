"""Verify role route scope separately from the pinned live gateway test."""

import json
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from model_server.team_mcp_bot import note_reference, token_from, viewer_endpoint
from model_server.team_mcp_node import load_settings
from model_server.team_roles import DEFAULT_WORKERS
from service_node.manager import ServiceNode


ROLES = ("viewer", *DEFAULT_WORKERS)


class TeamMCPSettingsTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.service = ServiceNode(self.root / "queue")
        self.queue = self.service.initialize(35441)
        self.jwks = self.root / "jwks.json"
        self.jwks.write_text(json.dumps({"keys": [{"kty": "RSA", "n": "example", "e": "AQAB"}]}))
        (self.root / "profile").mkdir()
        (self.root / "gateway").touch()
        self.settings = {
            "gateway_binary": "gateway", "service_state": "queue", "profile": "profile",
            "issuer": "https://identity.example", "audience": "robot-team",
            "jwks": "jwks.json", "listen_port": 35442, "roles": list(ROLES),
        }

    def load(self):
        path = self.root / "team.json"
        path.write_text(json.dumps(self.settings))
        with patch("model_server.team_mcp_node.MCPProfile.load") as profile:
            profile.return_value.identity.return_value = {"role": "cluster-reviewer"}
            with patch("model_server.team_mcp_node.checked_gateway", side_effect=lambda found: found):
                return load_settings(path)

    def test_named_worker_keeps_existing_keys_and_gets_its_own_private_gateway_route(self):
        old = self.service.read_key("worker-one")
        with patch.object(self.service, "compose", return_value="running"):
            with self.assertRaisesRegex(ValueError, "teamWorkersStopQueue"):
                self.service.register_worker("worker-qa")
        self.assertFalse((self.service.root / "worker-qa.key").exists())
        with patch.object(self.service, "compose", return_value=""):
            self.assertEqual(self.service.register_worker("worker-qa")["worker"], "worker-qa")
            self.service.enable_attempt_sharing()
        self.assertEqual(self.service.read_key("worker-one"), old)
        self.assertNotEqual(self.service.read_key("worker-qa"), old)
        self.assertNotEqual(self.service.read_key("gateway-worker-qa"), self.service.read_key("worker-qa"))
        with self.assertRaisesRegex(ValueError, "serviceNodeRole"):
            self.service.connection("gateway-worker-qa")
        self.settings.pop("roles")
        _, gateway, report = self.load()
        route = next(item for item in gateway["routes"] if item["name"] == "worker-qa")
        self.assertIn("worker-qa", report["endpoints"])
        self.assertIn("team_attempt_submit", json.dumps(route))
        self.assertIn("gateway-worker-qa.key", json.dumps(route))
        self.assertNotIn("notes_write", json.dumps(route["policies"]["mcpAuthorization"]))
        self.settings["roles"] = ["viewer", "worker-unknown"]
        with self.assertRaisesRegex(ValueError, "registered"):
            self.load()

    def test_each_route_has_its_own_listener_policy_and_credential_file(self):
        _, config, report = self.load()
        self.assertEqual(config["gateways"]["team-mcp"]["bindAddress"], "127.0.0.1")
        self.assertEqual(set(report["endpoints"]), set(ROLES))
        rendered = json.dumps(config)
        for role, route in zip(ROLES, config["routes"], strict=True):
            self.assertEqual(route["matches"], [{"path": {"exact": "/mcp/" + role}}])
            policy = route["policies"]["authorization"]["rules"][0]
            self.assertIn(f'jwt.sub == "{role}"', policy)
            self.assertIn(self.queue["project"], policy)
            backend = route["backends"][0]["mcp"]
            self.assertEqual(backend["statefulMode"], "stateless")
            target = backend["targets"][1]
            self.assertIn("127.0.0.1:35441", target["mcp"]["host"])
            key = Path(target["policies"]["backendAuth"]["key"]["value"]["file"])
            self.assertEqual(key.name, role + ".key")
            self.assertNotIn(self.service.read_key(role), rendered)
            tools = route["policies"]["mcpAuthorization"]["rules"][1]
            self.assertEqual("advance" in tools, role != "viewer")
            self.assertIn("team_status_read", route["policies"]["mcpAuthorization"]["rules"][0])
            self.assertEqual(backend["targets"][0]["stdio"]["args"][-2:], ["--status-role", role])
        self.assertNotIn("operator.key", rendered)

    def test_separate_legacy_gateway_needs_only_the_selected_role_key(self):
        remote = self.root / "remote"
        remote.mkdir(mode=0o700)
        for name in ("service.json", "viewer.key"):
            copy2(self.service.root / name, remote / name)
        self.settings.update(service_state="remote", roles=["viewer"])
        _, gateway, report = self.load()
        self.assertEqual(list(report["endpoints"]), ["viewer"])
        self.assertNotIn("attempt_sharing", report)
        self.assertNotIn("operator.key", json.dumps(gateway))

    def test_separate_gateway_accepts_a_named_worker_without_operator_or_direct_worker_key(self):
        with patch.object(self.service, "compose", return_value=""):
            self.service.register_worker("worker-qa")
            self.service.enable_attempt_sharing()
        remote = self.root / "remote"
        remote.mkdir(mode=0o700)
        for name in ("service.json", "api-tokens.json", "viewer.key", "gateway-worker-qa.key"):
            copy2(self.service.root / name, remote / name)
        self.settings.update(service_state="remote", roles=["viewer", "worker-qa"])
        _, gateway, report = self.load()
        self.assertEqual(list(report["endpoints"]), ["viewer", "worker-qa"])
        self.assertTrue(ServiceNode(remote).attempt_sharing(self.queue))
        self.assertIn("gateway-worker-qa.key", json.dumps(gateway["routes"][1]))
        self.assertFalse((remote / "operator.key").exists())
        key = remote / "gateway-worker-qa.key"
        key.write_text("a" * 43 + "\n")
        with self.assertRaisesRegex(ValueError, "authorization file differs"):
            self.load()

    def test_cannot_enable_admin_or_share_two_role_credentials(self):
        self.settings["roles"] = ["operator"]
        with self.assertRaisesRegex(ValueError, "Choose distinct"):
            self.load()
        self.settings["roles"] = ["worker-one", "worker-two"]
        key = self.service.root / "worker-two.key"
        key.write_text(self.service.read_key("worker-one"))
        with self.assertRaisesRegex(ValueError, "queue credential|authorization file differs"):
            self.load()

    def test_rejects_non_public_jwks_and_port_collision(self):
        self.jwks.write_text(json.dumps({"keys": [{"kty": "RSA", "p": "example"}]}))
        with self.assertRaisesRegex(ValueError, "public verification"):
            self.load()
        self.settings["listen_port"] = self.queue["task_port"]
        with self.assertRaisesRegex(ValueError, "separate Team MCP port"):
            self.load()

    def test_bot_adapter_uses_only_the_loopback_viewer_and_private_jwt(self):
        safe = "http://127.0.0.1:39365/mcp/viewer"
        self.assertEqual(viewer_endpoint(safe), safe)
        for endpoint in (safe.replace("viewer", "worker-one"), safe.replace("127.0.0.1", "example.org"), safe + "?unexpected=1"):
            with self.subTest(endpoint=endpoint), self.assertRaisesRegex(ValueError, "viewer address"):
                viewer_endpoint(endpoint)
        token = self.root / "viewer.jwt"
        token.touch(mode=0o600)
        token.write_text("header.claims.signature\n")
        self.assertEqual(token_from(token), "header.claims.signature")
        token.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "owner-only"):
            token_from(token)

    def test_optional_team_memory_only_routes_three_read_operations(self):
        self.settings["team_memory_port"] = 35443
        with self.assertRaisesRegex(ValueError, "owner-only regular file"):
            self.load()
        key = self.service.root / "team-memory.key"
        key.touch(mode=0o600)
        key.write_text("a" * 43 + "\n")
        _, config, report = self.load()
        self.assertEqual(report["team_memory"]["tools"], ["bm_list", "bm_read", "bm_search"])
        for route in config["routes"]:
            target = route["backends"][0]["mcp"]["targets"][2]
            self.assertEqual(target["mcp"], {"host": "http://127.0.0.1:35443/mcp"})
            self.assertEqual(target["policies"]["backendAuth"]["key"]["value"]["file"], str(key))
            rules = route["policies"]["mcpAuthorization"]["rules"]
            self.assertIn('mcp.tool.target == "memory" && mcp.tool.name in ["bm_list", "bm_read", "bm_search"]', rules)
            self.assertTrue(all("bm_write" not in rule for rule in rules))
        self.settings["team_memory_port"] = 35442
        with self.assertRaisesRegex(ValueError, "separate Team Memory port"):
            self.load()

    def test_bot_note_reference_is_limited_to_approved_content(self):
        reference = "approved/" + ("4" * 64) + ".md"
        self.assertEqual(note_reference(reference), reference)
        for invalid in ("private/main.md", "approved/../main.md", "memory://team/" + reference):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "approved Team Memory"):
                note_reference(invalid)

    def test_metrics_use_a_separate_loopback_port(self):
        self.settings["metrics_port"] = 35444
        _, config, report = self.load()
        self.assertEqual(config["config"]["statsAddr"], "127.0.0.1:35444")
        self.assertEqual(report["metrics"]["url"], "http://127.0.0.1:35444/metrics")
        self.settings["metrics_port"] = 35442
        with self.assertRaisesRegex(ValueError, "separate local metrics port"):
            self.load()


if __name__ == "__main__":
    unittest.main()
