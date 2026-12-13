import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from model_server.mcp_node import gateway_config
from model_server.mcp_profile import MCPProfile


class MCPNodeTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name).resolve()
        self.instructions = b"# Cluster reviewer\r\nRead the current skill before you begin.\r\n"
        self.skill = b"---\nname: cluster-review\ndescription: Inspect an approved cluster.\n---\n"
        self.skill_path = self.root / "skills" / "cluster-review" / "SKILL.md"
        self.skill_path.parent.mkdir(parents=True)
        self.skill_path.write_bytes(self.skill)
        (self.root / "AGENTS.md").write_bytes(self.instructions)
        self.manifest = {
            "schema_version": 1, "project": "demo", "role": "reviewer", "revision": 5,
            "instructions_sha256": sha256(self.instructions).hexdigest(),
            "skills": [{"name": "cluster-review", "revision": 3, "sha256": sha256(self.skill).hexdigest()}],
        }

    def load_profile(self):
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))
        return MCPProfile.load(self.root)

    def test_reads_exact_profile_and_skill_revisions(self):
        profile = self.load_profile()
        instructions = profile.read_instructions()
        self.assertEqual(instructions["markdown"].encode(), self.instructions)
        self.assertEqual(instructions["profile_revision"], 5)
        skill = profile.read_skill("cluster-review", 3)
        self.assertEqual(skill["markdown"].encode(), self.skill)
        self.assertEqual(skill["revision"], 3)
        self.assertEqual(skill["profile_revision"], 5)
        with self.assertRaisesRegex(ValueError, "unavailable"):
            profile.read_skill("cluster-review", 2)

    def test_rejects_unapproved_bytes(self):
        self.skill_path.write_bytes(self.skill + b"local edit")
        with self.assertRaisesRegex(ValueError, "published SHA-256"):
            self.load_profile()

    def test_rejects_link_to_a_valid_file(self):
        other = self.root / "copy.md"
        other.write_bytes(self.skill)
        self.skill_path.unlink()
        self.skill_path.symlink_to(other)
        with self.assertRaisesRegex(ValueError, "regular files"):
            self.load_profile()

    def test_rejects_repeated_skill_and_boolean_revision(self):
        self.manifest["skills"].append(self.manifest["skills"][0])
        with self.assertRaisesRegex(ValueError, "only one revision"):
            self.load_profile()
        self.manifest["skills"].pop()
        self.manifest["revision"] = True
        with self.assertRaisesRegex(ValueError, "positive integer"):
            self.load_profile()

    def test_traversal_string_is_rejected_before_file_selection(self):
        self.manifest["skills"][0]["name"] = "../private"
        with self.assertRaisesRegex(ValueError, "lowercase profile identifier"):
            self.load_profile()

    def test_valid_empty_skill_catalog(self):
        self.manifest["skills"] = []
        self.assertEqual(self.load_profile().list_skills()["skills"], [])

    def test_gateway_requires_matching_role_before_any_tools(self):
        profile = self.load_profile()
        config = gateway_config(profile, self.root, 18790, self.root / "main.key", 18791,
                                "https://issuer.example.org", "mcp-node", self.root / "public.json")
        self.assertEqual(config["gateways"]["mcp-node"]["bindAddress"], "127.0.0.1")
        policies = config["mcp"]["policies"]
        self.assertEqual(policies["jwtAuth"]["mode"], "strict")
        rules = policies["mcpAuthorization"]["rules"]
        for rule in rules:
            self.assertIn('jwt.project == "demo" && jwt.role == "reviewer"', rule)
        self.assertIn("cluster_instructions", rules[0])
        self.assertIn("jwt.cluster_read == true", rules[1])
        self.assertNotIn("plan_placement", "".join(rules))

    def test_gateway_rejects_same_port_and_insecure_issuer(self):
        profile = self.load_profile()
        with self.assertRaisesRegex(ValueError, "separate MCP Node port"):
            gateway_config(profile, self.root, 18790, self.root / "main.key", 18790,
                           "https://issuer.example.org", "mcp-node", self.root / "public.json")
        with self.assertRaisesRegex(ValueError, "HTTPS identity"):
            gateway_config(profile, self.root, 18790, self.root / "main.key", 18791,
                           "http://issuer.example.org", "mcp-node", self.root / "public.json")
