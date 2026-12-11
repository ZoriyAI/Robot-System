"""Cold-boot Robot X with journal failures injected into isolated disks."""

from contextlib import contextmanager
from pathlib import Path
import json
import os
import select
import subprocess
import sys
from tempfile import mkdtemp
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from boot_kernel import request_qemu_exit, sha256
from robot_journal import CURRENT_MAGIC, LEGACY_STATE_BYTES, NOTE, RECORD_BYTES, record, write_disk


@contextmanager
def session(disk, transcript):
    command = [sys.executable, "-B", "boot_kernel.py", "--interactive", "--accel", "tcg",
               "--state-disk", str(disk)]
    data = bytearray()
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, start_new_session=True) as guest:
        def receive(marker, offset=0):
            deadline = time.monotonic() + 35
            while marker not in data[offset:]:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([guest.stdout], [], [], remaining)[0]:
                    raise TimeoutError(bytes(data[-2000:]))
                chunk = os.read(guest.stdout.fileno(), 4096)
                if not chunk:
                    raise RuntimeError(bytes(data[-2000:]))
                data.extend(chunk)
            return data[offset:].decode(errors="replace")

        def send(line, marker=b"robot> "):
            offset = len(data)
            guest.stdin.write((line + "\r").encode())
            guest.stdin.flush()
            return receive(marker, offset)

        try:
            startup = receive(b"robot> ")
            runtime = Path(next(line.split(": ", 1)[1] for line in startup.splitlines()
                                if line.startswith("Kernel artifacts: ")))
            yield startup, send
            send("exit", b"ROBOT_USER_EXIT status=0")
            request_qemu_exit(runtime / "qmp.sock")
            if guest.wait(timeout=8) != 0:
                raise RuntimeError("QEMU failed to exit cleanly")
        finally:
            transcript.write_bytes(data)
            if guest.poll() is None:
                os.killpg(guest.pid, 15)
                guest.wait(timeout=8)


def main():
    folder = Path(mkdtemp(prefix="journal-fault-", dir=ROOT / ".runs"))
    fixtures = {}
    for name in ("tail", "middle", "legacy"):
        path = folder / name / "state.img"
        path.parent.mkdir()
        fixtures[name] = path
    initial = record(1, NOTE, b"Prior committed note")
    tail = fixtures["tail"]
    write_disk(tail, [initial])
    with tail.open("r+b") as stream:
        stream.seek(3 * RECORD_BYTES)
        stream.write(record(2, NOTE, b"Interrupted write", magic=CURRENT_MAGIC)[:25])
    with session(tail, folder / "tail.log") as (startup, send):
        assert "ROBOT_STATE_TAIL_RECOVERED" in startup
        assert "memory: Prior committed note" in send("memory")
        assert "saved #2" in send("remember Recovered append")
    with session(tail, folder / "cold.log") as (startup, send):
        assert "ROBOT_STATE_TAIL_RECOVERED" not in startup
        assert "memory: Recovered append" in send("memory")

    middle = fixtures["middle"]
    write_disk(middle, [initial, record(2, NOTE, b"Remaining record")])
    with middle.open("r+b") as stream:
        stream.seek(RECORD_BYTES)
        stream.write(b"\xff" * (2 * RECORD_BYTES))
    before = sha256(middle)
    with session(middle, folder / "middle.log") as (startup, send):
        assert "ROBOT_STATE_UNAVAILABLE" in startup
        assert "state unavailable" in send("remember must not write")
    assert sha256(middle) == before

    legacy = fixtures["legacy"]
    legacy.write_bytes(initial.ljust(LEGACY_STATE_BYTES, b"\0"))
    old = sha256(legacy)
    with session(legacy, folder / "legacy.log") as (_, send):
        assert "memory: Prior committed note" in send("memory")
    assert sha256(legacy) == old

    before_compaction = sha256(tail)
    compact = subprocess.run([sys.executable, "-B", "boot_kernel.py", "--compact-state", str(tail),
                              "--keep-notes", "1"], cwd=ROOT, check=True, capture_output=True, text=True)
    snapshot = Path(next(line.split(": ", 1)[1] for line in compact.stdout.splitlines()
                         if line.startswith("Guest state disk: ")))
    with session(snapshot, folder / "snapshot.log") as (_, send):
        assert "memory: Recovered append" in send("memory")
        assert "saved #2" in send("remember Snapshot continuation")
    assert sha256(tail) == before_compaction

    receipt = {"result": "pass", "accelerator": "tcg", "cold_boots": 5,
               "torn_tail_then_append": True, "cold_append_readback": True,
               "middle_damage_left_intact": True, "legacy_read_left_intact": True,
               "compact_snapshot_append": True, "compact_source_unchanged": True}
    (folder / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(folder, receipt)


if __name__ == "__main__":
    main()
