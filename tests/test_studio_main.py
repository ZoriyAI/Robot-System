from http.client import HTTPConnection
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlsplit

from studio_main import StudioMain


class StudioMainTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "studio-main"
        self.cluster = StudioMain(self.path)
        self.addCleanup(self.cluster.shutdown)

    @staticmethod
    def request(url, origin=None):
        link = urlsplit(url)
        ticket = parse_qs(link.fragment)["studio"][0]
        peer = HTTPConnection(link.hostname, link.port, timeout=6)
        try:
            peer.request("POST", "/manage/panel-handoff", json.dumps({"ticket": ticket}),
                         {"Content-Type": "application/json", "Origin": origin or "http://" + link.netloc})
            with peer.getresponse() as result:
                return result.status, json.load(result)
        finally:
            peer.close()

    def test_local_handoff_is_short_lived_and_consumed_once(self):
        url = self.cluster.open()["url"]
        key = (self.path / "operator.key").read_text().strip()
        self.assertNotIn(key, url)
        self.assertEqual(self.request(url, "https://foreign.example")[0], 404)
        self.assertEqual(self.request(url), (200, {"operator_key": key}))
        self.assertEqual(self.request(url)[0], 403)
        fresh = self.cluster.open()["url"]
        self.assertEqual(urlsplit(url).port, urlsplit(fresh).port)
        self.assertNotEqual(fresh, url)
        for ticket in (self.path / "handoffs").glob("*.json"):
            ticket.write_text('{"expires":0}')
        self.assertEqual(self.request(fresh)[0], 403)

    def test_restart_keeps_project_settings_and_keys(self):
        previous_url = self.cluster.open()["url"]
        keys = [(self.path / name).read_bytes() for name in ("operator.key", "client.key", "status.key", "node-ed25519")]
        config = self.path / "main.json"
        original = config.read_bytes()
        proc = self.cluster.process
        self.cluster.shutdown()
        self.assertIsNotNone(proc.poll())
        current_url = self.cluster.open()["url"]
        self.assertEqual(urlsplit(previous_url).netloc, urlsplit(current_url).netloc)
        self.assertEqual(config.read_bytes(), original)
        self.assertEqual(keys, [(self.path / name).read_bytes()
                               for name in ("operator.key", "client.key", "status.key", "node-ed25519")])
        self.assertEqual(config.stat().st_mode & 0o777, 0o600)
        self.assertEqual(len(set(keys)), len(keys))

    def test_other_listener_keeps_the_existing_mains_address(self):
        port = urlsplit(self.cluster.open()["url"]).port
        self.cluster.shutdown()
        with socket.socket() as occupied:
            occupied.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            occupied.bind(("127.0.0.1", port))
            occupied.listen()
            with self.assertRaisesRegex(ValueError, "main_saved_port_busy"):
                self.cluster.open()
        self.assertEqual(urlsplit(self.cluster.open()["url"]).port, port)
