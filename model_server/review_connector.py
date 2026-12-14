"""Serve one signed outside review over JSON Streamable HTTP."""

import argparse
from contextvars import ContextVar
from dataclasses import dataclass, field
import json
import logging
import os
from pathlib import Path
import re
from time import time
from urllib.parse import urlsplit

from service_node.cloud_proposals import PROPOSAL_TOOL
from service_node.cloud_review import CLOUD_TASK_TOOL

from .mcp_node import PROFILE_TOOLS, port_number
from .mcp_profile import read_bytes
from .outside_review_bot import OutsideReviewBot


REVIEW_TOOLS = frozenset((*PROFILE_TOOLS, CLOUD_TASK_TOOL, PROPOSAL_TOOL))
LOGGER = logging.getLogger("uvicorn.error")
PROBE_CLIENT = ContextVar("review_connector_probe", default=False)


def https_origin(value):
    if (not isinstance(value, str)
            or not re.fullmatch(r"https://[a-zA-Z0-9][a-zA-Z0-9.-]*(?::[0-9]{1,5})?", value)
            or urlsplit(value).port == 0):
        raise ValueError("Use an exact HTTPS origin without a path.")
    return value


@dataclass(frozen=True)
class Settings:
    port: int
    gateway_port: int
    path: str = field(repr=False)
    mcp_token: str = field(repr=False)
    expires: int
    tools: frozenset[str]
    public_origin: str
    client_origins: tuple[str, ...]

    @classmethod
    def load(cls, path):
        path = path.expanduser().absolute()
        info = path.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Use an owner-only connector configuration.")
        config = json.loads(read_bytes(path.parent, (path.name,)))
        required = {"port", "gateway_port", "path", "mcp_token", "expires", "tools", "public_origin"}
        if not isinstance(config, dict) or set(config) - {"client_origins"} != required:
            raise ValueError("Provide the private settings for one review connector.")
        route = config["path"]
        credential = config["mcp_token"]
        expires = config["expires"]
        tools = config["tools"]
        clients = config.get("client_origins", [])
        if not isinstance(route, str) or not re.fullmatch(r"/mcp/(?:review|phone)/[A-Za-z0-9_-]{32,128}", route):
            raise ValueError("Use a private invitation path with a random component.")
        if (not isinstance(credential, str) or len(credential) > 8192
                or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", credential)):
            raise ValueError("Provide a signed review credential.")
        if type(expires) is not int or not time() < expires <= time() + 86400:
            raise ValueError("Use an invitation with up to 24 hours remaining.")
        if (not isinstance(tools, list) or len(tools) > len(REVIEW_TOOLS)
                or any(not isinstance(tool, str) or tool not in REVIEW_TOOLS for tool in tools)
                or CLOUD_TASK_TOOL not in tools or len(set(tools)) != len(tools)):
            raise ValueError("Select the assigned task tool and any approved review tools.")
        if not isinstance(clients, list) or len(clients) > 4:
            raise ValueError("Provide at most four additional exact HTTPS origins.")
        port, gateway_port = port_number(config["port"]), port_number(config["gateway_port"])
        if port == gateway_port:
            raise ValueError("Use a separate port for the review connector.")
        return cls(port, gateway_port, route, credential, expires, frozenset(tools),
                   https_origin(config["public_origin"]), tuple(https_origin(origin) for origin in clients))


def create_app(settings):
    from mcp.server import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.server.transport_security import TransportSecuritySettings
    from mcp.types import CallToolResult, TextContent, ToolAnnotations
    from starlette.responses import Response

    adapter = OutsideReviewBot(f"http://127.0.0.1:{settings.gateway_port}/mcp/cloud-reviewer", settings.mcp_token)
    sdk = MCPServer(
        name="robot-system-review", title="Robot-System Review", version="1.0.0",
        instructions="Use cloud_task_read by its exact name with the assigned task ID for connection checks. "
                     "The invitation authorizes only the assigned review.",
    )
    read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
    write_review = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)

    def result(payload):
        return CallToolResult(content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
                              structuredContent=payload)

    async def cluster_instructions() -> CallToolResult:
        """Read the instructions approved for this review."""
        return result(await adapter.call("cluster_instructions", {}))

    async def skills_list() -> CallToolResult:
        """List the skills and revisions approved for this review."""
        return result(await adapter.call("skills_list", {}))

    async def skills_read(name: str, revision: int) -> CallToolResult:
        """Read the selected skill at its approved revision."""
        return result(await adapter.call("skills_read", {"name": name, "revision": revision}))

    async def cloud_task_read(task_id: str) -> CallToolResult:
        """Read the assigned task and its SHA-256. This tool is read-only."""
        if task_id != adapter.invitation.task_id:
            raise ToolError("This invitation cannot read the requested task.")
        task = await adapter.read_task()
        LOGGER.info("%s", json.dumps({"event": CLOUD_TASK_TOOL, "result": "matched",
                                     "probe_client": PROBE_CLIENT.get(), "at": round(time())}))
        return result(task)

    async def cloud_review_submit(task_id: str, submission_id: str, task_sha256: str,
                                  summary: str, evidence: list[str]) -> CallToolResult:
        """Submit the invited report using the digest from the task read."""
        if task_id != adapter.invitation.task_id or submission_id != adapter.invitation.submission_id:
            raise ToolError("This invitation cannot submit the requested report.")
        receipt = await adapter.store_review(task_sha256, summary, evidence)
        LOGGER.info("%s", json.dumps({"event": PROPOSAL_TOOL, "result": receipt["disposition"],
                                     "probe_client": PROBE_CLIENT.get(), "at": round(time())}))
        return result(receipt)

    for tool in (cluster_instructions, skills_list, skills_read, cloud_task_read, cloud_review_submit):
        name = tool.__name__
        if name in settings.tools:
            annotations = write_review if name == PROPOSAL_TOOL else read_only
            sdk.tool(annotations=annotations)(tool)

    local_host = f"127.0.0.1:{settings.port}"
    public_host = urlsplit(settings.public_origin).netloc
    transport = sdk.streamable_http_app(
        streamable_http_path=settings.path, json_response=True, stateless_http=True, max_request_body_size=32_768,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[local_host, "127.0.0.1", public_host],
            allowed_origins=[f"http://{local_host}", settings.public_origin, *settings.client_origins],
        ),
    )

    async def app(scope, receive, send):
        if scope["type"] == "http" and (scope["path"] != settings.path or time() >= settings.expires):
            await Response(status_code=404)(scope, receive, send)
            return
        agent = dict(scope.get("headers", [])).get(b"user-agent")
        stamp = PROBE_CLIENT.set(agent == b"Robot-System-connectivity-check/1")
        try:
            await transport(scope, receive, send)
        finally:
            PROBE_CLIENT.reset(stamp)

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("settings", type=Path)
    args = parser.parse_args()
    try:
        import uvicorn

        settings = Settings.load(args.settings)
        app = create_app(settings)
    except (ImportError, OSError, ValueError) as error:
        parser.exit(1, f"Review connector: {error}\n")
    uvicorn.run(app, host="127.0.0.1", port=settings.port, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
