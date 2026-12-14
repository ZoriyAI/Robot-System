"""Verify the proposal envelope, append-only write and exact native receipt."""

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_node.cloud_proposals import encoded, proposal, proposal_id, submit_proposal
from service_node.manager import CLOUD_PROPOSAL_ROLE, QueueUnavailable, ServiceNode, cloud_review_tag


TASK = "3aff50c6-c922-4a58-bb65-255089a91375"
SUBMISSION = "5542b64d-1cba-41e5-bedc-71f74693b525"
SOURCE = "a" * 64


class CloudProposalTests(unittest.TestCase):
    def setUp(self):
        room = TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.node = ServiceNode(Path(room.name) / "state")
        self.config = self.node.initialize(34322)
        with patch.object(self.node, "compose", return_value=""):
            self.node.enable_cloud_review()
            self.node.enable_cloud_proposals()

    def submitted(self, summary="Verified the public date."):
        return submit_proposal(self.node, TASK, SUBMISSION, SOURCE, summary, ["Listed in release notes."])

    def receipt(self, summary="Verified the public date."):
        data = proposal(TASK, SUBMISSION, SOURCE, summary, ["Listed in release notes."])
        return {"key":proposal_id(data), "role":"review", "version":1, "body":encoded(data).decode()}

    def test_writer_uses_its_one_native_tag_and_note_capability(self):
        tokens = self.node.read_authorization()["tokens"]
        role = next(token for token in tokens if token["id"] == CLOUD_PROPOSAL_ROLE)
        self.assertEqual(role["capabilities"], ["read", "write-notes"])
        self.assertEqual(role["scope"], {"tags_include": [cloud_review_tag(self.config["project"])]})

    @patch("service_node.cloud_proposals.read_cloud_task", return_value={"sha256":SOURCE})
    def test_exact_readback_distinguishes_saved_and_uncertain_acknowledgment(self, read):
        row = self.receipt()
        for acknowledgement, expected in (({"results":[{"ok":True,"version":1}]}, "stored"),
                                          ({"results":[{"ok":True,"version":1,"replayed":True}]}, "replayed"),
                                          (QueueUnavailable("disconnect"), "recovered")):
            with self.subTest(expected=expected), patch.object(self.node, "task_operation", side_effect=[acknowledgement,row]) as rpc:
                result = self.submitted()
            change = rpc.call_args_list[0].args[3]["ops"][0]
            self.assertEqual((change["expectedVersion"],change["idempotencyKey"]), (0,row["key"]))
            self.assertEqual(rpc.call_args_list[0].args[1:3],(CLOUD_PROPOSAL_ROLE,"notes_write"))
            self.assertEqual(result["receipt_sha256"],sha256(row["body"].encode()).hexdigest())
            self.assertEqual(result["disposition"],expected)

    @patch("service_node.cloud_proposals.read_cloud_task", return_value={"sha256":SOURCE})
    def test_reused_id_with_different_report_preserves_existing_note(self, read):
        with patch.object(self.node, "task_operation", side_effect=[ValueError("conflict"),self.receipt()]):
            with self.assertRaisesRegex(ValueError, "cloudProposalConflict"):
                self.submitted("Changed my conclusion.")

    @patch("service_node.cloud_proposals.read_cloud_task", return_value={"sha256":"b" * 64})
    def test_stale_source_digest_never_writes(self, read):
        with patch.object(self.node, "task_operation") as rpc:
            with self.assertRaisesRegex(ValueError, "cloudProposalStale"):
                self.submitted()
        rpc.assert_not_called()
