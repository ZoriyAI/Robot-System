from base64 import b64encode
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from model_server.cluster_enrollment import NodePanel
from model_server.cluster_fingerprint import HostKey, node_endpoint
from model_server.cluster_gateway import Replica, RoutingPool
from model_server.common import Conflict


class EnrollmentTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = self.root / "main.json"
        self.settings = {"replicas": []}
        self.config.write_text(json.dumps(self.settings))
        (self.root / "ssh.key").write_text("fixture")
        fingerprint_blob = b"\0\0\0\x0bssh-ed25519\0\0\0 " + b"k" * 32
        self.host = HostKey("192.0.2.4", 22, b64encode(fingerprint_blob).decode("ascii"))
        self.prepare = Mock(return_value=8192)
        self.attach = Mock()
        self.pool = RoutingPool()
        self.panel = NodePanel(self.config, self.settings, {"identities": {"lab": "ssh.key"}},
                               "operator-key", set(), "status-key", lambda: {"nodes": []},
                               self.prepare, self.attach, Mock(), self.pool.set_maintenance, self.pool.set_location)
        self.data = {"node": "example-node", "host": self.host.address, "identity": "lab",
                     "model": "model-4b", "revision": "b" * 64, "worker_key": "a" * 43,
                     "fingerprint": self.host.fingerprint}

    def test_wrong_fingerprint_leaves_the_registry_unchanged(self):
        with patch("model_server.cluster_enrollment.scan_host_key", return_value=self.host):
            with self.assertRaisesRegex(ValueError, "differs from the trusted"):
                self.panel.add({**self.data, "fingerprint": "SHA256:" + "f" * 43})
        self.assertEqual(json.loads(self.config.read_text()), self.settings)
        self.prepare.assert_not_called()

    def test_success_persists_only_after_a_worker_probe(self):
        with patch("model_server.cluster_enrollment.scan_host_key", return_value=self.host):
            receipt = self.panel.add(self.data)
        self.assertEqual(receipt["context_window"], 8192)
        row, = json.loads(self.config.read_text())["replicas"]
        self.assertEqual(row["node"], "example-node")
        self.assertEqual((self.root / row["ssh"]["known_hosts_file"]).read_text(), self.host.known_hosts_line())
        key_path = self.root / row["key_file"]
        self.assertEqual(key_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(self.data["worker_key"], self.config.read_text())
        self.prepare.assert_called_once()
        self.attach.assert_called_once()

    def test_scan_targets_only_explicit_addresses(self):
        for address in ("example.test", "0.0.0.0", "224.0.0.1", "fe80::1%eth0"):
            with self.subTest(address=address), self.assertRaises(ValueError):
                node_endpoint(address, 22)

    def test_pausing_last_ready_node_requires_consent_and_persists_before_routing_changes(self):
        with patch("model_server.cluster_enrollment.scan_host_key", return_value=self.host):
            self.panel.add(self.data)
        node = self.data["node"]
        replica = Replica(node, self.data["model"], self.data["revision"], 8788, "test-worker")
        self.pool.report(replica)
        with self.assertRaisesRegex(Conflict, "unavailable"):
            self.panel.maintenance({"node": node, "enabled": True})
        with patch("model_server.cluster_enrollment.save_config", side_effect=OSError("disk unavailable")):
            with self.assertRaises(OSError):
                self.panel.maintenance({"node": node, "enabled": True, "allow_outage": True})
        self.assertTrue(self.pool.status()["nodes"][0]["ready"])
        outcome = self.panel.maintenance({"node": node, "enabled": True, "allow_outage": True})
        self.assertTrue(outcome["maintenance"])
        row, = json.loads(self.config.read_text())["replicas"]
        self.assertTrue(row["maintenance"])
        restarted = RoutingPool()
        restarted.report(replica, maintenance=row["maintenance"])
        self.assertTrue(restarted.status()["nodes"][0]["connected"])
        self.assertEqual(restarted.models(), [])

    def test_node_location_is_explicit_and_preserved_across_probe_refresh(self):
        with patch("model_server.cluster_enrollment.scan_host_key", return_value=self.host):
            self.panel.add({**self.data, "location": "local"})
        node = self.data["node"]
        replica = Replica(node, self.data["model"], self.data["revision"], 8788, "test-worker")
        self.pool.report(replica, location="local")
        self.panel.update_location({"node": node, "location": "cloud"})
        self.pool.report(replica)
        self.assertEqual(self.pool.status()["nodes"][0]["location"], "cloud")
        row, = json.loads(self.config.read_text())["replicas"]
        self.assertEqual(row["location"], "cloud")
        acquired, _ = self.pool.take(self.data["model"])
        with self.assertRaisesRegex(Conflict, "active request"):
            self.panel.update_location({"node": node, "location": "local"})
        self.pool.finish(acquired)
