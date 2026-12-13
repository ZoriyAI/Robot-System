"""Protect the private, repeatable Service Node setup and scoped requests."""

from pathlib import Path
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_node.manager import ServiceNode


class ServiceNodeTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.node = ServiceNode(Path(temporary.name) / "team")
        self.settings = self.node.initialize(34301)

    def test_repeat_setup_preserves_keys_and_limits_workers(self):
        first = self.node.connection("worker-one")
        self.assertEqual(self.node.initialize(34301), self.settings)
        self.assertEqual(self.node.connection("worker-one"), first)
        self.assertNotEqual(self.node.connection("worker-two")["token"], first["token"])
        with self.assertRaises(ValueError):
            self.node.connection("operator")
        with self.assertRaises(ValueError):
            self.node.initialize(34302)
        claims = json.loads((self.node.root / "api-tokens.json").read_text())["tokens"]
        roles = {entry["id"]: entry for entry in claims}
        self.assertEqual(roles["viewer"]["capabilities"], ["read"])
        self.assertEqual(roles["worker-one"]["capabilities"], ["read", "advance"])
        self.assertEqual(roles["worker-one"]["scope"], {"tags_include": [self.settings["project"]]})

    def test_doctor_uses_v4_item_listing_and_calls_memory(self):
        with patch.object(self.node, "task_operation", return_value={"items": []}) as tasks:
            with patch.object(self.node, "compose", return_value='{"project":"main","read":true}') as memory:
                checked = self.node.check()
        tasks.assert_called_once_with(self.node.load(), "viewer", "items_read", {"select": "list", "limit": 1})
        self.assertTrue(checked["memory"])
        self.assertEqual(memory.call_args.args[1], ["exec", "-T", "memory", "python", "-"])

    def test_task_submission_uses_scoped_parent_and_request_id(self):
        request = "c08790bd-2943-4d68-b5fa-1fa2726f9d88"
        with patch.object(self.node, "create_item", side_effect=[{"id": "root"}, {"id": "task"}]) as write:
            result = self.node.create_task("Test recovery", "Read the same note after restart.", request)
        root, child = (call.args[1] for call in write.call_args_list)
        self.assertEqual(root["tags"], [self.settings["project"]])
        self.assertEqual(child["parentId"], "root")
        self.assertEqual(child["idempotencyKey"], request)
        self.assertEqual(result["id"], "task")


if __name__ == "__main__":
    unittest.main()
