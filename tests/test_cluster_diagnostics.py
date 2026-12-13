import json
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock

from model_server.cluster_diagnostics import export_report, probe_worker
from model_server.cluster_gateway import Replica, RoutingPool


class DiagnosticsTest(unittest.TestCase):
    def setUp(self):
        self.replica = Replica("private-machine", "private-model", "a" * 64, 8788, "private-credential")

    def probe(self, status, value):
        peer = MagicMock()
        response = peer.getresponse.return_value.__enter__.return_value
        response.status = status
        response.read.return_value = json.dumps(value).encode()
        return probe_worker(self.replica, lambda *_: peer)

    def test_probe_distinguishes_catalog_failures(self):
        self.assertEqual(self.probe(401, {}), ("credential_denied", None))
        self.assertEqual(self.probe(503, {}), ("worker_unavailable", None))
        self.assertEqual(self.probe(200, {"data": [{"id": "another-model"}]}), ("model_missing", None))
        self.assertEqual(self.probe(200, {"wrong": "format"}), ("invalid_response", None))
        catalog = {"data": [{"id": self.replica.model, "context_window": 8192}]}
        self.assertEqual(self.probe(200, catalog), ("ready", 8192))
        self.assertEqual(probe_worker(self.replica, Mock(side_effect=ConnectionRefusedError)), ("unreachable", None))

    def test_redacted_report_has_aliases_age_and_verified_reasons_only(self):
        clock = SimpleNamespace(value=10)
        pool = RoutingPool(lambda: clock.value)
        pool.report(self.replica, ready=False, transport="ssh", probe=("credential_denied", 42))
        clock.value = 12
        source = pool.status()
        source["nodes"][0].update(host="private-host-address", prompt="private-prompt", key="private-key")
        exported = export_report(source)
        data, = exported["nodes"]
        self.assertEqual((data["node"], data["model"]), ("node-1", "model-1"))
        self.assertEqual((data["last_probe_age_ms"], data["last_probe_duration_ms"]), (2000, 42))
        self.assertEqual(data["routing_reason"], "credential_denied")
        for marker in ("private-", "deployment_revision", self.replica.revision):
            self.assertNotIn(marker, json.dumps(exported))
        clock.value = 46
        self.assertEqual(pool.status()["nodes"][0]["routing_reason"], "stale")

    def test_maintenance_and_active_request_remain_distinct(self):
        pool = RoutingPool()
        pool.report(self.replica, context_window=8192, probe=("ready", 10))
        worker = pool.take("private-model")[0]
        self.assertEqual(pool.status()["nodes"][0]["routing_reason"], "busy")
        pool.set_maintenance("private-machine", True, True, lambda: None)
        details = pool.status()["nodes"][0]
        self.assertEqual(details["routing_reason"], "maintenance")
        self.assertTrue(details["connected"] and details["active"])
        pool.finish(worker)
