"""Cold-boot Robot X with journal failures injected into isolated disks."""

import argparse
from contextlib import contextmanager
from functools import partial
from pathlib import Path
import json
import os
import select
import shutil
import subprocess
import sys
from tempfile import mkdtemp
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from boot_kernel import boot, build, project_state_path, request_qemu_exit, sha256, source_identity
from robot_journal import CURRENT_MAGIC, LEGACY_STATE_BYTES, NOTE, RECORD_BYTES, record, write_disk


def limited_write_environment(folder, bytes_per_second):
    qemu = shutil.which("qemu-system-x86_64")
    if not qemu:
        raise RuntimeError("QEMU is required for the journal boot checks")
    folder.mkdir()
    launcher = folder / "qemu-system-x86_64"
    launcher.write_text(f'''#!{sys.executable}
import os
import sys

arguments = [value + ",throttling.bps-write={bytes_per_second}"
             if "id=state_disk,format=raw," in value else value for value in sys.argv[1:]]
os.execv({qemu!r}, [{qemu!r}, *arguments])
''')
    launcher.chmod(0o700)
    return {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}"}


@contextmanager
def session(disk, transcript, env=None, *, accel, transport):
    command = [sys.executable, "-B"]
    if transport == "ahci":
        command += [__file__, "--boot-sata-fixture", str(disk), "--accel", accel]
    else:
        command += ["boot_kernel.py", "--interactive", "--accel", accel, "--state-disk", str(disk)]
    data = bytearray()
    with subprocess.Popen(command, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, start_new_session=True, env=env) as guest:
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


def boot_sata_fixture(state, accel):
    state = project_state_path(state)
    work = Path(mkdtemp(prefix="journal-sata-boot-", dir=ROOT / ".runs"))
    print(f"Kernel artifacts: {work}", flush=True)
    identity, _ = source_identity()
    _, disk = build(work, identity, qemu_ahci=True)
    boot(work, disk, state, identity, True, accel=accel, sata_serial="ROBOTX_STATE")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transport", choices=("virtio", "ahci"), default="virtio")
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="tcg")
    parser.add_argument("--boot-sata-fixture", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.boot_sata_fixture:
        boot_sata_fixture(args.boot_sata_fixture, args.accel)
        return
    boot_case = partial(session, accel=args.accel, transport=args.transport)
    sata = args.transport == "ahci"
    runs = ROOT / ".runs"
    runs.mkdir(exist_ok=True)
    folder = Path(mkdtemp(prefix="journal-fault-", dir=runs))
    fixtures = {}
    for name in ("tail", "middle", "legacy", "stalled"):
        path = folder / name / "state.img"
        path.parent.mkdir()
        fixtures[name] = path
    initial = record(1, NOTE, b"Prior committed note")
    tail = fixtures["tail"]
    write_disk(tail, [initial])
    with tail.open("r+b") as stream:
        stream.seek(3 * RECORD_BYTES)
        stream.write(record(2, NOTE, b"Interrupted write", magic=CURRENT_MAGIC)[:25])
    write_budget = 256
    slow = limited_write_environment(folder / "slow-qemu", write_budget)
    with boot_case(tail, folder / "tail.log", env=slow) as (startup, send):
        if sata:
            assert "ROBOT_STATE_DISK_TRANSPORT ahci" in startup
        assert "ROBOT_STATE_TAIL_RECOVERED" in startup
        assert "memory: Prior committed note" in send("memory")
        assert "saved #2" in send("remember Recovered append")
        assert "saved #3" in send("task-add Confirm compact task")
        assert "[ ] #3 Confirm compact task" in send("checklist pending")
    with boot_case(tail, folder / "cold.log") as (startup, send):
        assert "ROBOT_STATE_TAIL_RECOVERED" not in startup
        assert "memory: Recovered append" in send("memory")
        assert "[ ] #3 Confirm compact task" in send("checklist pending")

    middle = fixtures["middle"]
    write_disk(middle, [initial, record(2, NOTE, b"Remaining record")])
    with middle.open("r+b") as stream:
        stream.seek(RECORD_BYTES)
        stream.write(b"\xff" * (2 * RECORD_BYTES))
    before = sha256(middle)
    with boot_case(middle, folder / "middle.log") as (startup, send):
        assert "ROBOT_STATE_UNAVAILABLE" in startup
        assert "state unavailable" in send("remember must not write")
    assert sha256(middle) == before

    legacy = fixtures["legacy"]
    legacy.write_bytes(initial.ljust(LEGACY_STATE_BYTES, b"\0"))
    old = sha256(legacy)
    with boot_case(legacy, folder / "legacy.log") as (startup, send):
        if sata:
            assert "ROBOT_AHCI_UNAVAILABLE" in startup and "ROBOT_STATE_UNAVAILABLE" in startup
            assert "state unavailable" in send("remember legacy stays untouched")
        else:
            assert "memory: Prior committed note" in send("memory")
    assert sha256(legacy) == old

    def copy_state(path, *command_options):
        result = subprocess.run([sys.executable, "-B", "boot_kernel.py", *command_options, str(path)],
                                cwd=ROOT, check=True, capture_output=True, text=True)
        return Path(next(line.split(": ", 1)[1] for line in result.stdout.splitlines()
                         if line.startswith("Guest state disk: ")))

    migrated = copy_state(legacy, "--grow-state")
    with boot_case(migrated, folder / "migrated.log") as (startup, send):
        if sata:
            assert "ROBOT_STATE_DISK_TRANSPORT ahci" in startup
        assert "memory: Prior committed note" in send("memory")
        assert "saved #2" in send("remember Migrated append")
    assert sha256(legacy) == old

    before_compaction = sha256(tail)
    snapshot = copy_state(tail, "--keep-notes", "1", "--compact-state")
    mapping = json.loads((snapshot.parent / "compaction.json").read_text())["active_task_ids"]
    task_id = mapping["3"]
    with boot_case(snapshot, folder / "snapshot.log") as (_, send):
        assert "memory: Recovered append" in send("memory")
        assert "saved #3" in send(f"done {task_id}")
        assert "already done" in send(f"done {task_id}")
        assert "saved #4" in send("remember Snapshot continuation")
    with boot_case(snapshot, folder / "snapshot-cold.log") as (startup, send):
        assert f"[x] #{task_id} Confirm compact task" in startup
        assert "already done" in send(f"done {task_id}")
    assert sha256(tail) == before_compaction

    stalled = fixtures["stalled"]
    write_disk(stalled, [initial])
    stall_budget = 32
    blocked = limited_write_environment(folder / "stalled-qemu", stall_budget)
    with boot_case(stalled, folder / "stalled.log", env=blocked) as (_, send):
        reply = send("remember Do not acknowledge an uncertain save")
        fault = "ROBOT_AHCI_COMMAND_FAILED" if sata else "ROBOT_BLOCK_TIMEOUT"
        assert fault in reply and "save uncertain" in reply, reply
        assert "saved #" not in reply, reply
        assert "state unavailable" in send("remember Must stay fail closed")
    with boot_case(stalled, folder / "stalled-cold.log") as (_, send):
        memory = send("memory")
        assert "memory: Prior committed note" in memory
        assert "Must stay fail closed" not in memory

    receipt = {"result": "pass", "accelerator": args.accel, "transport": args.transport, "cold_boots": 9,
               "torn_tail_then_append": True, "cold_append_readback": True,
               "middle_damage_left_intact": True, "legacy_disk_left_intact": True,
               "legacy_read_left_intact": not sata,
               "legacy_support": "requires_current_disk_copy" if sata else "direct_read",
               "legacy_migration_copy": True,
               "compact_snapshot_append": True, "compact_source_unchanged": True,
               "snapshot_done_idempotent_after_reboot": True,
               "slow_storage_write_bps": write_budget,
               "stalled_storage_write_bps": stall_budget,
               "stalled_storage_no_ack_and_no_followup_write": True,
               "stalled_storage_cold_prior_note": True}
    (folder / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(folder, receipt)


if __name__ == "__main__":
    main()
