"""Expose only an invited task and its bounded report to an MCP bot."""

import argparse
from base64 import urlsafe_b64decode
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlsplit

from service_node.cloud_proposals import PROPOSAL_TOOL, encoded, proposal, proposal_id
from service_node.cloud_review import CLOUD_TASK_TOOL, task_projection
from service_node.manager import CLOUD_REVIEW_ROLE, TASK_ID

from .mcp_node_probe import unpack
from .team_mcp_bot import token_from


SKILL_NAME = "signed-outside-review"
SKILL_REVISION = 1
MAX_SKILL_BYTES = 8192


def outside_endpoint(value):
    parts = urlsplit(value)
    if (parts.scheme != "http" or parts.hostname != "127.0.0.1" or not parts.port
            or parts.username or parts.password or parts.query or parts.fragment
            or parts.path != "/mcp/cloud-reviewer"):
        raise ValueError("Use a privately forwarded loopback review address.")
    return value


@dataclass(frozen=True)
class Invitation:
    task_id: str
    submission_id: str

    @classmethod
    def from_credential(cls, credential):
        try:
            if len(credential) > 8192:
                raise ValueError
            _, payload, _ = credential.split(".")
            claims = json.loads(urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            if (not isinstance(claims, dict) or claims.get("role") != CLOUD_REVIEW_ROLE
                    or claims.get("sub") != CLOUD_REVIEW_ROLE):
                raise ValueError
            ids = (claims.get("task_id"), claims.get("submission_id"))
            if not all(isinstance(value, str) and TASK_ID.fullmatch(value) for value in ids):
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("Use a signed review invitation with a task ID and report ID.") from None
        # These fields select the requests. Team MCP verifies the signature and authorizes each request.
        return cls(*ids)


class OutsideReviewBot:
    def __init__(self, endpoint, credential):
        self.endpoint = outside_endpoint(endpoint)
        self.invitation = Invitation.from_credential(credential)
        self.credential = credential
        self.task_digest = None

    async def call(self, tool, arguments):
        from httpx2 import AsyncClient
        from mcp import Client
        from mcp.client.streamable_http import streamable_http_client

        async with AsyncClient(headers={"Authorization": f"Bearer {self.credential}"},
                               trust_env=False, timeout=12, follow_redirects=False) as http:
            async with Client(streamable_http_client(self.endpoint, http_client=http)) as client:
                return unpack(await client.call_tool(tool, arguments))

    async def read_task(self):
        task_id = self.invitation.task_id
        observed = await self.call(CLOUD_TASK_TOOL, {"task_id": task_id})
        projected = task_projection({"id":task_id, "title":observed.get("title"), "description":observed.get("description")})
        if projected != observed:
            raise ValueError("The approved task ID or SHA-256 failed verification.")
        return projected

    async def read_assignment(self):
        self.task_digest = None
        projected = await self.read_task()
        skill = await self.call("skills_read", {"name":SKILL_NAME, "revision":SKILL_REVISION})
        markdown = skill.get("markdown")
        if (skill.get("name") != SKILL_NAME or skill.get("revision") != SKILL_REVISION
                or not isinstance(markdown, str) or len(markdown.encode("utf-8")) > MAX_SKILL_BYTES
                or sha256(markdown.encode("utf-8")).hexdigest() != skill.get("sha256")):
            raise ValueError("The assigned review skill failed SHA-256 verification.")
        self.task_digest = projected["sha256"]
        return {**projected, "approved_skill":markdown, "skill_sha256":skill["sha256"]}

    async def submit_report(self, summary, evidence):
        if self.task_digest is None:
            raise ValueError("Read the invited task before sending a report.")
        return await self.store_review(self.task_digest, summary, evidence)

    async def store_review(self, task_sha256, summary, evidence):
        entry = proposal(self.invitation.task_id, self.invitation.submission_id, task_sha256, summary, evidence)
        arguments = {name:value for name,value in entry.items() if name != "schema"}
        result = await self.call(PROPOSAL_TOOL, arguments)
        expected_sha = sha256(encoded(entry)).hexdigest()
        if (result.get("task_id") != entry["task_id"] or result.get("receipt_id") != proposal_id(entry)
                or result.get("receipt_sha256") != expected_sha
                or result.get("disposition") not in ("stored", "replayed", "recovered")):
            raise ValueError("The queue did not confirm this report and its SHA-256.")
        return result


def serve(adapter):
    from mcp.server import MCPServer
    from mcp.types import ToolAnnotations

    server = MCPServer("Robot-System invited reviewer")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False))
    async def read_outside_assignment() -> dict:
        """Read the only task in this invitation and verify its approved review skill."""
        return await adapter.read_assignment()

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False))
    async def submit_outside_report(summary: str, evidence: list[str]) -> dict:
        """Send a short reviewed result for the task you read. Reuse identical text when retrying."""
        return await adapter.submit_report(summary, evidence)

    server.run(transport="stdio")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    args = parser.parse_args()
    try:
        credential = token_from(args.token_file)
    except (OSError, ValueError):
        parser.exit(1, "Outside review: provide an owner-only file with the signed invitation.\n")
    try:
        serve(OutsideReviewBot(args.endpoint, credential))
    except (ImportError, OSError, ValueError) as error:
        parser.exit(1, f"Outside review: {error}\n")


if __name__ == "__main__":
    main()
