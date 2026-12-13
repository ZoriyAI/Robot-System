from hashlib import sha256
import io
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch

from model_server.bot_node import REQUIRED_ROLE_FILES, copy_gateway_pairing, copy_role_files, main, pair_gateway, runtime


class BotRolePreservationTest(unittest.TestCase):
    def test_reinstall_retains_exact_instruction_bytes(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old", root / "new"
            for relative in REQUIRED_ROLE_FILES:
                for profile in (old, new):
                    (profile / relative).parent.mkdir(parents=True, exist_ok=True)
                (old / relative).write_bytes(b"Role: cluster support.\r\n")
                (new / relative).write_bytes(b"Release defaults.\n")
            receipts = copy_role_files(old, new)
            self.assertEqual(set(receipts), REQUIRED_ROLE_FILES)
            for relative in REQUIRED_ROLE_FILES:
                self.assertEqual((new / relative).read_bytes(), (old / relative).read_bytes())
                self.assertEqual(receipts[relative], sha256((old / relative).read_bytes()).hexdigest())

    def test_reinstall_keeps_existing_gateway_token_and_authority(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            old, new = root / "old", root / "new"
            (old / "state/data").mkdir(parents=True)
            (new / "state").mkdir(parents=True)
            token = "zc_" + "a" * 32
            (old / "main-gateway.key").write_text(token + "\n", encoding="ascii")
            (old / "state/.secret_key").write_bytes(b"encryption key")
            (old / "state/data/devices.db").write_bytes(b"device metadata")
            (old / "state/config.toml").write_text('[gateway]\npaired_tokens = ["encrypted-hash"]\n')

            config = copy_gateway_pairing(old, new, "[gateway]\nport = 42618\n")
            self.assertEqual(tomllib.loads(config)["gateway"]["paired_tokens"], ["encrypted-hash"])
            self.assertEqual((new / "state/.secret_key").read_bytes(), b"encryption key")
            self.assertEqual((new / "state/data/devices.db").read_bytes(), b"device metadata")
            self.assertEqual((new / "main-gateway.key").stat().st_mode & 0o777, 0o600)
            with patch("model_server.bot_node.call") as gateway:
                self.assertEqual(pair_gateway(new, "test", 42618), token)
                gateway.assert_called_once_with(42618, "/api/status", timeout=3,
                                                extra_headers={"Authorization": "Bearer " + token})

    def test_runtime_retries_a_virtual_environment_that_has_python_without_pip(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            python = root / "bot-venv/bin/python"
            python.parent.mkdir(parents=True)
            python.touch()
            commands = [CompletedProcess([], 1), CompletedProcess([], 0), CompletedProcess([], 0)]
            with patch("model_server.bot_node.APP", root), patch("model_server.bot_node.subprocess.run",
                                                                side_effect=commands) as run:
                runtime()
            self.assertEqual(run.call_args_list[0].args[0], [str(python), "-m", "pip", "--version"])
            self.assertEqual(run.call_args_list[1].args[0], ["/usr/bin/python3", "-m", "venv", str(root / "bot-venv")])
            self.assertTrue((root / "bot-venv/robot-mcp-2.3.0").is_file())

    def test_install_cli_sets_a_consistent_creation_mask_for_the_service_account(self):
        with (
            patch("model_server.bot_node.sys.argv", ["bot_node", "install"]),
            patch("model_server.bot_node.sys.stdin", io.StringIO("{}")),
            patch("model_server.bot_node.sys.stdout", io.StringIO()),
            patch("model_server.bot_node.os.umask") as creation_mask,
            patch("model_server.bot_node.install") as install,
        ):
            def checked_install(*args):
                creation_mask.assert_called_once_with(0o022)
                return {}

            install.side_effect = checked_install
            main()
