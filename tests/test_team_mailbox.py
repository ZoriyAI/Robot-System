"""Cover the Team Mail gateway's role and transport boundaries."""

from pathlib import Path
import unittest

from model_server.team_mailbox import gateway_config, validated_roster
from model_server.team_mailbox_stdio import local_role_url


class TeamMailConfigurationTests(unittest.TestCase):
    def test_unsafe_member_names_and_colliding_ports_are_rejected(self):
        for members in (["alice", "alice"], ["alice", "all"], ["alice", "viewer"], ["alice", "../foo"]):
            with self.subTest(members=members), self.assertRaises(ValueError):
                validated_roster("test-mail", members, 39377, 39376)
        with self.assertRaises(ValueError):
            validated_roster("test-mail", ["alice", "bob"], 39377, 39377)

    def test_every_role_has_its_own_exact_route_and_backend_key(self):
        state = Path("/private/team-mail")
        config = gateway_config(state, {"members": ["alice", "bob"], "project": "test-mail",
                                         "backend_port": 39377, "gateway_port": 39376})
        self.assertEqual(config["gateways"]["team-mail"]["bindAddress"], "127.0.0.1")
        for role, peer, route in zip(("alice", "bob"), ("bob", "alice"), config["routes"]):
            with self.subTest(role=role):
                self.assertEqual(route["matches"], [{"path": {"exact": "/mcp/" + role}}])
                rule, = route["policies"]["authorization"]["rules"]
                self.assertIn(f'jwt.project == "test-mail" && jwt.sub == "{role}" && jwt.role == "{role}"', rule)
                self.assertIn(f'mcp.tool.arguments.to in ["{peer}"]', rule)
                tools, = route["policies"]["mcpAuthorization"]["rules"]
                self.assertIn('["inbox", "receipts", "send"]', tools)
                target, = route["backends"][0]["mcp"]["targets"]
                self.assertEqual(target["mcp"]["host"], "https://127.0.0.1:39377/mcp")
                self.assertEqual(target["policies"]["backendAuth"]["key"]["value"]["file"],
                                 str(state / "upstream-keys" / role))
                self.assertEqual(target["policies"]["backendTLS"]["root"], str(state / "agora/tls/ca.pem"))

    def test_stdio_uses_only_an_explicit_local_role_address(self):
        endpoint = "http://127.0.0.1:39376/mcp/worker"
        self.assertEqual(local_role_url(endpoint), endpoint)
        for bad in (endpoint + "?claim=x", "http://127.0.0.1/mcp/worker", "http://127.0.0.1:39376/mcp",
                    "https://example.net/mcp/worker", "http://username@127.0.0.1:39376/mcp/worker"):
            with self.subTest(endpoint=bad), self.assertRaises(ValueError):
                local_role_url(bad)


if __name__ == "__main__":
    unittest.main()
