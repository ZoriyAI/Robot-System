import io
from pathlib import Path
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
