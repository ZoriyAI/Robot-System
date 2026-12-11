from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

from boot_kernel import request_qemu_exit


class QmpTests(unittest.TestCase):
    def test_exit_after_event_before_greeting(self):
        incoming = io.BytesIO(
            b'{"event":"STOP"}\n'
            b'{"QMP":{"version":{},"capabilities":[]}}\n'
            b'{"return":{}}\n'
            b'{"event":"SHUTDOWN"}\n'
            b'{"return":{}}\n'
        )
        with patch("boot_kernel.socket.socket") as socket:
            control = socket.return_value.__enter__.return_value
            control.makefile.return_value = incoming
            request_qemu_exit(Path("qmp.sock"))

        self.assertEqual(control.sendall.call_args_list, [
            call(b'{"execute": "qmp_capabilities"}\n'),
            call(b'{"execute": "quit"}\n'),
        ])


    def test_exit_from_deep_directory(self):
        with TemporaryDirectory() as work, socket.socket(socket.AF_UNIX) as server:
            folder = Path(work) / ("nested-" * 18)
            folder.mkdir()
            monitor = folder / "qmp.sock"
            self.assertGreater(len(os.fsencode(monitor)), 107)
            directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
            try:
                server.bind(f"/proc/self/fd/{directory}/qmp.sock")
            finally:
                os.close(directory)
            server.listen(1)
            server.settimeout(3)

            def serve():
                commands = []
                client, _ = server.accept()
                with client, client.makefile("rb") as stream:
                    client.settimeout(3)
                    client.sendall(b'{"QMP":{"capabilities":[]}}\n')
                    for _ in range(2):
                        commands.append(json.loads(stream.readline())["execute"])
                        client.sendall(b'{"return":{}}\n')
                return commands

            with ThreadPoolExecutor(max_workers=1) as pool:
                exchange = pool.submit(serve)
                request_qemu_exit(monitor)
                self.assertEqual(exchange.result(), ["qmp_capabilities", "quit"])
