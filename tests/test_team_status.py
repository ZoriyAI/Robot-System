from unittest import TestCase
from unittest.mock import Mock

from service_node.overview import team_status


PROJECT = "robot-service-1234567890ab"
TASK = "12345678-0000-4000-8000-000000000001"
BLOCKER = "87654321-0000-4000-8000-000000000010"
VIRTUAL_TASK = {"id": TASK[:8], "title": "Team review", "role": "queue", "description": "private test text"}


def page(rows, total=None):
    size = total if total is not None else len(rows)
    return {"items": rows, "page": {"total": size, "truncated": size > len(rows)}}


class TeamStatusTests(TestCase):
    def setUp(self):
        self.node = Mock()
        self.config = {"project": PROJECT}
        self.node.load.return_value = self.config

    def test_project_counts_and_wait_reason_come_from_the_native_queue(self):
        self.node.task_operation.side_effect = [
            {"active": page([]), "blocked": page([{**VIRTUAL_TASK, "blockType": "dependency"}], 10),
             "stalled": [], "claimSummary": {"active": 7, "expired": 2, "unclaimed": 4}},
            {**page([]), "reason": "dependency_unmet"},
        ]
        data = team_status(self.node, role="worker-one")
        self.assertEqual(data["project"], PROJECT)
        self.assertEqual(data["claim_counts"]["expired"], 2)
        self.assertEqual(data["wait_reason"], "dependency_unmet")
        self.assertEqual(data["blocked"]["total"], 10)
        self.assertTrue(data["blocked"]["truncated"])
        self.assertEqual(data["blocked"]["items"], [{"id": TASK[:8], "title": "Team review", "role": "queue",
                                                     "block_type": "dependency"}])
        scopes = [(entry.args[1], entry.args[2], entry.args[3]["select"]) for entry in self.node.task_operation.call_args_list]
        self.assertEqual(scopes, [("worker-one", "items_read", "context"), ("worker-one", "items_read", "next")])

    def test_short_id_resolves_to_full_task_and_confirms_worker_and_gate(self):
        self.node.task_operation.side_effect = [
            {"id": TASK},
            {"item": VIRTUAL_TASK, "claimDetail": {"claimedBy": "api:worker-two", "isExpired": False,
                                                     "claimExpiresAt": "2026-12-14T00:01:00.000Z"},
             "gateStatus": {"canAdvance": False, "missing": [], "blockedBy": "dependency", "blockers": [{"id": BLOCKER}]}},
        ]
        data = team_status(self.node, TASK[:8])
        self.assertEqual(data["item"]["id"], TASK)
        self.assertEqual(data["lease"]["worker"], "worker-two")
        self.assertEqual(data["gate"]["dependency_ids"], [BLOCKER])
        self.assertFalse(data["gate"]["can_advance"])
        self.assertEqual(self.node.task_operation.call_args.args[3]["itemId"], TASK)

    def test_unavailable_source_cannot_look_like_an_empty_queue(self):
        self.node.task_operation.return_value = {}
        with self.assertRaisesRegex(ValueError, "teamStatusUnavailable"):
            team_status(self.node)
        self.node.task_operation.side_effect = ValueError("native detail must not be exposed")
        with self.assertRaisesRegex(ValueError, "^teamStatusUnavailable$"):
            team_status(self.node, TASK)

    def test_invalid_id_is_refused_before_contacting_the_queue(self):
        with self.assertRaisesRegex(ValueError, "teamStatusTaskId"):
            team_status(self.node, "unscoped")
        self.node.load.assert_not_called()
