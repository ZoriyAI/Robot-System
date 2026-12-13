from base64 import b64encode
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from model_server.cluster_enrollment import NodePanel
from model_server.cluster_fingerprint import HostKey, node_endpoint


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
        self.panel = NodePanel(self.config, self.settings, {"identities": {"lab": "ssh.key"}},
                               "operator-key", set(), "status-key", lambda: {"nodes": []},
                               self.prepare, self.attach, Mock())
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
