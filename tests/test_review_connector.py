"""Check the outside review connector's fixed protocol and invitation boundaries."""

from base64 import urlsafe_b64encode
from dataclasses import replace
from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import AsyncMock, patch

from model_server.review_connector import REVIEW_TOOLS, Settings, create_app
from service_node.cloud_review import task_projection


TASK = "7b22d858-a2cf-44af-91b5-94664194b3cb"
REPORT = "ae124754-8396-4ff7-a34c-82df0b5b0720"
ROUTE = "/mcp/review/" + "a" * 32
BASE = "http://127.0.0.1:39545"
HEADERS = {"Accept": "application/json, text/event-stream", "MCP-Protocol-Version": "2025-11-25"}


def config(**overrides):
    claims = {"role": "cloud-reviewer", "sub": "cloud-reviewer", "task_id": TASK, "submission_id": REPORT}
    segment = urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return {"port": 39545, "gateway_port": 39546, "path": ROUTE, "tools": sorted(REVIEW_TOOLS),
            "mcp_token": "header." + segment + ".signature", "expires": int(time()) + 600,
            "public_origin": "https://review.example.org", **overrides}


class ReviewSettingsTests(unittest.TestCase):
    def test_owner_only_configuration_and_bounded_tool_catalog(self):
        with TemporaryDirectory() as root:
            path = Path(root) / "connector.json"
            path.touch(mode=0o600)
            path.write_text(json.dumps(config()))
            self.assertEqual(Settings.load(path).tools, REVIEW_TOOLS)
            path.write_text(json.dumps(config(tools=["cloud_task_read", "items_read"])))
            with self.assertRaisesRegex(ValueError, "approved review tools"):
                Settings.load(path)
            path.chmod(0o644)
            with self.assertRaisesRegex(ValueError, "owner-only"):
                Settings.load(path)


@unittest.skipUnless(find_spec("mcp") and find_spec("starlette"), "Install the pinned MCP stack for HTTP tests")
class ReviewConnectorHTTPTests(unittest.TestCase):
    def settings(self):
        cfg = config()
        return Settings(cfg["port"], cfg["gateway_port"], cfg["path"], cfg["mcp_token"], cfg["expires"],
                        REVIEW_TOOLS, cfg["public_origin"], ())

    def client(self, settings=None):
        from starlette.testclient import TestClient

        return TestClient(create_app(settings or self.settings()), base_url=BASE)

    def rpc(self, client, method, params=None, *, headers=None):
        return client.post(ROUTE, headers={**HEADERS, **(headers or {})},
                           json={"jsonrpc": "2.0", "id": "catalog-test", "method": method, "params": params or {}})

    def test_advertised_discovery_has_valid_responses(self):
        with self.client() as client:
            hello = self.rpc(client, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                                    "clientInfo": {"name": "SDK test", "version": "1"}}).json()["result"]
            self.assertEqual(hello["serverInfo"]["name"], "robot-system-review")
            self.assertEqual(hello["serverInfo"]["title"], "Robot-System Review")
            self.assertIn("tools", hello["capabilities"])
            self.assertEqual(self.rpc(client, "prompts/list").json()["result"], {"prompts": []})
            self.assertEqual(self.rpc(client, "resources/list").json()["result"], {"resources": []})
            unsupported = self.rpc(client, "tools/search").json()
            self.assertEqual(unsupported["id"], "catalog-test")
            self.assertEqual(unsupported["error"]["code"], -32601)
            catalog = self.rpc(client, "tools/list").json()["result"]["tools"]
            self.assertEqual({tool["name"] for tool in catalog}, REVIEW_TOOLS)

    def test_rejects_untrusted_origins_and_expired_invitation(self):
        with self.client() as client:
            self.assertEqual(self.rpc(client, "tools/list", headers={"Origin": "https://unrelated.example"}).status_code, 403)
            self.assertEqual(client.post("/mcp/viewer", json={}).status_code, 404)
        with self.client(replace(self.settings(), expires=int(time()) - 1)) as client:
            self.assertEqual(self.rpc(client, "tools/list").status_code, 404)

    def test_read_only_catalog_keeps_the_assigned_task_boundary(self):
        settings = replace(self.settings(), tools=frozenset({"cloud_task_read"}))
        projected = task_projection({"id":TASK, "title":"Release check", "description":"The device job timed out."})
        with patch("model_server.outside_review_bot.OutsideReviewBot.call", new_callable=AsyncMock) as upstream:
            upstream.return_value = projected
            with self.client(settings) as client:
                catalog = self.rpc(client, "tools/list").json()["result"]["tools"]
                self.assertEqual([tool["name"] for tool in catalog], ["cloud_task_read"])
                self.assertTrue(catalog[0]["annotations"]["readOnlyHint"])
                wrong = self.rpc(client, "tools/call", {"name":"cloud_task_read", "arguments":{"task_id":REPORT}})
                self.assertTrue(wrong.json()["result"]["isError"])
                upstream.assert_not_awaited()
                allowed = self.rpc(client, "tools/call", {"name":"cloud_task_read", "arguments":{"task_id":TASK}}).json()
                self.assertEqual(allowed["result"]["structuredContent"], projected)
                upstream.assert_awaited_once_with("cloud_task_read", {"task_id":TASK})
