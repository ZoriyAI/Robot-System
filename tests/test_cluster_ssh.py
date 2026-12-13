from pathlib import Path
import socket
from subprocess import DEVNULL
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from model_server.cluster_ssh import ManagedTunnel, SSHWorker, UnixWorkerConnection


class SSHWorkerTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for name in ("identity", "known hosts"):
            (self.root / name).write_text("test fixture")
        self.config = {"host": "192.0.2.1", "user": "ubuntu", "identity_file": "identity",
                       "known_hosts_file": "known hosts", "status_port": 18791}

    def test_needs_literal_ip_and_pinned_host_keys(self):
        with self.assertRaises(ValueError):
            SSHWorker.parse({**self.config, "host": "untrusted.example"}, self.root)
        with self.assertRaises(ValueError):
            SSHWorker.parse({**self.config, "user": "-oProxyCommand"}, self.root)
        with self.assertRaises(ValueError):
            SSHWorker.parse({**self.config, "status_port": 22}, self.root)
        (self.root / "known hosts").write_text("")
        with self.assertRaises(ValueError):
            SSHWorker.parse(self.config, self.root)

    def test_only_the_owned_socket_and_requested_status_port_are_forwarded(self):
        worker = SSHWorker.parse(self.config, self.root)
        path = self.root / "test.sock"
        command = worker.command(path, 8788, 35303)
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertIn("GlobalKnownHostsFile=/dev/null", command)
        self.assertIn("ExitOnForwardFailure=yes", command)
        self.assertIn(f'UserKnownHostsFile="{self.root / "known hosts"}"', command)
        self.assertIn(f"{path}:127.0.0.1:8788", command)
        self.assertIn("127.0.0.1:18791:127.0.0.1:35303", command)

    def test_worker_receives_an_explicit_loopback_host_and_port(self):
        worker, gateway = socket.socketpair()
        with worker, gateway:
            connection = UnixWorkerConnection(None, 8788, 2)
            connection.sock = gateway
            connection.request("GET", "/v1/models")
            wire = worker.recv(4096)
        self.assertEqual(wire.count(b"Host:"), 1)
        self.assertIn(b"Host: 127.0.0.1:8788\r\n", wire)

    def test_reconnect_uses_a_fresh_socket_after_a_backoff(self):
        worker = SSHWorker.parse(self.config, self.root)
        tunnel = ManagedTunnel(worker, 8788, self.root / "test", 35303)
        with (
            patch("model_server.cluster_ssh.subprocess.Popen") as new,
            patch("model_server.cluster_ssh.monotonic", side_effect=[0, 1, 4]),
        ):
            process = new.return_value
            process.poll.return_value = None
            tunnel.refresh()
            first = tunnel.path
            first.touch()
            new.assert_called_once_with(worker.command(first, 8788, 35303), stdout=DEVNULL)
            tunnel.refresh()
            process.poll.return_value = 1
            tunnel.refresh()
            self.assertFalse(first.exists())
            self.assertIsNone(tunnel.path)
            self.assertEqual(new.call_count, 1)
            tunnel.refresh()
            self.assertNotEqual(tunnel.path, first)
            self.assertEqual(new.call_count, 2)
            process.poll.return_value = None
            tunnel.close()
            process.terminate.assert_called_once()
        with self.assertRaises(OSError):
            UnixWorkerConnection(tunnel.path, 8788, 2).connect()
