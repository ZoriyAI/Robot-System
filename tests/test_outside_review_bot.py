"""Verify the bot's signed assignment binding and native receipt checks."""

from base64 import urlsafe_b64encode
from hashlib import sha256
import json
import unittest
from unittest.mock import AsyncMock, call, patch

from model_server.outside_review_bot import Invitation, OutsideReviewBot, outside_endpoint
from service_node.cloud_proposals import encoded, proposal, proposal_id
from service_node.cloud_review import task_projection


TASK_ID = "7b22d858-a2cf-44af-91b5-94664194b3cb"
REPORT_ID = "ae124754-8396-4ff7-a34c-82df0b5b0720"
URL = "http://127.0.0.1:39445/mcp/cloud-reviewer"


def credential(**overrides):
    fields = {"role":"cloud-reviewer", "sub":"cloud-reviewer", "task_id":TASK_ID, "submission_id":REPORT_ID, **overrides}
    return "header." + urlsafe_b64encode(json.dumps(fields).encode()).decode().rstrip("=") + ".signature"


class OutsideReviewBotTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.task = task_projection({"id":TASK_ID, "title":"Check public docs", "description":"One approved source."})
        self.skill = {"name":"signed-outside-review", "revision":1, "markdown":"# Approved review"}
        self.skill["sha256"] = sha256(self.skill["markdown"].encode()).hexdigest()
        self.bot = OutsideReviewBot(URL, credential())

    def test_requires_private_receiver_and_dedicated_signed_claims(self):
        self.assertEqual(Invitation.from_credential(credential()), Invitation(TASK_ID, REPORT_ID))
        for token in (credential(submission_id=[]), credential(role="viewer"), credential(task_id=None), "broken"):
            with self.subTest(token_syntax=bool(token)):
                with self.assertRaisesRegex(ValueError, "signed review invitation"):
                    Invitation.from_credential(token)
        for value in (URL+"?task=1", URL.replace("127.0.0.1","localhost"),
                      URL.replace("/cloud-reviewer","/viewer"), URL.replace("127.0.0.1","test.invalid")):
            with self.assertRaisesRegex(ValueError, "loopback"):
                outside_endpoint(value)

    async def test_checks_assignment_and_skill_before_returning_one_exact_receipt(self):
        entry = proposal(TASK_ID, REPORT_ID, self.task["sha256"], "Reviewed", ["The cited field is present."])
        result = {"task_id":TASK_ID, "receipt_id":proposal_id(entry),
                  "receipt_sha256":sha256(encoded(entry)).hexdigest(), "disposition":"stored"}
        remote = AsyncMock(side_effect=[self.task, self.skill, result, {**result, "disposition":"replayed"}])
        with patch.object(self.bot, "call", remote):
            with self.assertRaisesRegex(ValueError, "Read the invited task"):
                await self.bot.submit_report("Reviewed", [])
            self.assertEqual((await self.bot.read_assignment())["approved_skill"], self.skill["markdown"])
            self.assertEqual(await self.bot.submit_report(entry["summary"], entry["evidence"]), result)
            self.assertEqual((await self.bot.submit_report(entry["summary"],entry["evidence"]))["disposition"], "replayed")
        payload = {name:value for name,value in entry.items() if name != "schema"}
        self.assertEqual(remote.await_args_list, [
            call("cloud_task_read", {"task_id":TASK_ID}), call("skills_read", {"name":"signed-outside-review", "revision":1}),
            call("cloud_review_submit", payload), call("cloud_review_submit", payload),
        ])

    async def test_refuses_wrong_task_skill_and_receipt_bytes(self):
        with patch.object(self.bot, "call", AsyncMock(return_value={**self.task, "sha256":"0"*64})):
            with self.assertRaisesRegex(ValueError, "task ID or SHA-256"):
                await self.bot.read_assignment()
        with patch.object(self.bot, "call", AsyncMock(side_effect=[self.task, {**self.skill, "markdown":"tampered"}])):
            with self.assertRaisesRegex(ValueError, "skill failed"):
                await self.bot.read_assignment()
            with self.assertRaisesRegex(ValueError, "Read the invited task"):
                await self.bot.submit_report("Review", [])
        with patch.object(self.bot, "call", AsyncMock(side_effect=[self.task, self.skill, {"task_id":TASK_ID}])):
            await self.bot.read_assignment()
            with self.assertRaisesRegex(ValueError, "did not confirm"):
                await self.bot.submit_report("Review", [])


if __name__ == "__main__":
    unittest.main()
