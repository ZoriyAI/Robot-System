"""Build a bootable x86-64 robot disk and prove the UEFI-to-kernel handoff in QEMU."""

from argparse import ArgumentParser
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import socket
import subprocess
import time

from robot_journal import (
    STATE_BYTES, STATE_SECTORS, VALID_STATE_SIZES, checklist_records, compact_disk,
    import_checklist, load_records, write_disk,
)
from vm_transport import connect_local_socket


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "kernel"
FIRMWARE = Path("/usr/share/OVMF")
GUEST_MEMORY_MIB = 256
KERNEL_SOURCES = (
    "arch.c", "arch.h", "block.c", "block.h", "boot.h", "entry.S", "kernel.c", "memory.c", "memory.h",
    "traps.S", "uart.c", "uefi.c", "user_abi.h", "user_blob.S", "pci.h",
)
USER_SOURCES = ("user/console.c", "user/console.ld.S")
COMPILE_FLAGS = (
    "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-ffreestanding", "-fPIC",
    "-fvisibility=hidden", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
    "-fno-ident", "-fcf-protection=none", "-mno-red-zone", "-mgeneral-regs-only",
    "-maccumulate-outgoing-args",
)
LINK_FLAGS = (
    "-mi386pep", "--subsystem", "10", "--entry", "efi_main", "--image-base", "0",
    "--enable-reloc-section", "--no-insert-timestamp", "--disable-auto-import", "--no-undefined",
    "--file-alignment", "0x1000", "--strip-all",
)


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def source_identity():
    paths = [f"kernel/{name}" for name in KERNEL_SOURCES] + list(USER_SOURCES)
    digests = {name: sha256(ROOT / name) for name in paths}
    return hashlib.sha256(json.dumps(digests, sort_keys=True).encode()).hexdigest()[:16], digests


def seed_state(path, instructions):
    write_disk(path, checklist_records(instructions.read_text(encoding="utf-8"), instructions))


def project_state_path(path):
    path = path.resolve()
    if (not path.is_relative_to(ROOT / ".runs") or path.name != "state.img"
            or not path.is_file() or path.stat().st_size not in VALID_STATE_SIZES):
        raise ValueError("Expected a Robot X state.img of a supported size from a project run")
    return path


def grow_state(old_path, new_path):
    source = project_state_path(old_path)
    if source.stat().st_size == STATE_BYTES:
        raise ValueError("The selected disk already uses the current journal format")
    write_disk(new_path, [raw for _, _, raw in load_records(source)])


def build(run, build_id, *, user_fault_fixture=False, qemu_ahci=False):
    esp = run / "esp"
    image = esp / "EFI/BOOT/BOOTX64.EFI"
    image.parent.mkdir(parents=True)
    disk = run / "robot-kernel.img"
    with (run / "build.log").open("w") as log:
        def run_build(args):
            subprocess.run(args, stdout=log, stderr=log, check=True, cwd=run)

        run_build(["gcc", "-E", "-P", "-x", "c", "-I", str(SOURCE),
                   str(ROOT / "user/console.ld.S"), "-o", "console.ld"])
        fixture_flags = ["-DROBOT_TEST_USER_FAULT"] if user_fault_fixture else []
        run_build(["gcc", *COMPILE_FLAGS, *fixture_flags, "-I", str(SOURCE),
                   "-c", str(ROOT / "user/console.c"), "-o", "console.o"])
        run_build(["ld", "-nostdlib", "--no-undefined", "-T", "console.ld",
                   "-o", "console.elf", "console.o"])
        run_build(["objcopy", "-O", "binary", "console.elf", "console.bin"])
        objects = []
        sources = KERNEL_SOURCES + (("block_ahci.c",) if qemu_ahci else ())
        for name in sources:
            source = SOURCE / name
            if source.suffix not in (".c", ".S"):
                continue
            output = run / (source.stem + ".o")
            flags = COMPILE_FLAGS if source.suffix == ".c" else ()
            if qemu_ahci:
                flags = (*flags, "-DROBOT_QEMU_AHCI")
            run_build(["gcc", *flags, f'-DROBOT_BUILD_ID="{build_id}"',
                       "-c", str(source), "-o", str(output)])
            objects.append(str(output))
        run_build(["ld", *LINK_FLAGS, "-o", str(image), *objects])
        run_build(["qemu-img", "convert", "-f", "vvfat", "-O", "raw", f"fat:16:{esp}", str(disk)])
    with disk.open("r+b") as image_file:
        mbr = image_file.read(512)
        partition_type_offset = 446 + 4
        if mbr[510:512] != b"\x55\xaa" or mbr[partition_type_offset] not in (0x04, 0x06, 0x0e):
            raise RuntimeError("Unexpected FAT16 boot image layout")
        # Mark the generated partition as the EFI system partition.
        image_file.seek(partition_type_offset)
        image_file.write(b"\xef")
    return image, disk


def drain_console(connection, received):
    while True:
        try:
            chunk = connection.recv(4096)
        except BlockingIOError:
            break
        if not chunk:
            break
        received.extend(chunk)
    return received.decode(errors="replace").replace("\r\n", "\n")


def wait_for_kernel(process, build_id, connection, received):
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        transcript = drain_console(connection, received)
        if "ROBOT_BOOT_ERROR " in transcript or "ROBOT_KERNEL_FAULT " in transcript:
            raise RuntimeError("Kernel reported a boot failure in serial.log")
        entry = f"ROBOT_UEFI_ENTRY build={build_id}"
        booted = f"ROBOT_KERNEL_BOOT_OK build={build_id}"
        memory = re.search(r"ROBOT_KERNEL_MEMORY descriptors=(\d+) conventional_pages=(\d+)", transcript)
        if memory and booted + "\n" in transcript:
            markers = [entry, "ROBOT_KERNEL_STACK_OK", memory[0], booted]
            positions = [transcript.find(marker) for marker in markers]
            if positions[0] < 0 or not all(a < b for a, b in zip(positions, positions[1:])):
                raise RuntimeError("Serial boot markers did not arrive in the expected order")
            descriptors, pages = map(int, memory.groups())
            if descriptors <= 0 or not 0 < pages <= (GUEST_MEMORY_MIB * 1024 * 1024) // 4096:
                raise RuntimeError("Kernel reported an invalid guest memory map")
            return descriptors, pages
        if process.poll() is not None:
            raise RuntimeError(f"QEMU stopped before the kernel marker, exit {process.returncode}")
        select.select([connection.stdout], [], [], max(0, min(0.1, deadline - time.monotonic())))
    raise TimeoutError("Missing kernel boot marker; see serial.log and qemu.log")


def request_qemu_exit(monitor):
    with socket.socket(socket.AF_UNIX) as control:
        control.settimeout(5)
        connect_local_socket(control, monitor)
        with control.makefile("rb") as stream:
            deadline = time.monotonic() + 5
            while (remaining := deadline - time.monotonic()) > 0:
                control.settimeout(remaining)
                line = stream.readline()
                if not line:
                    raise RuntimeError("QMP disconnected before the greeting")
                greeting = json.loads(line)
                if isinstance(greeting, dict) and "QMP" in greeting:
                    break
                if not isinstance(greeting, dict) or "event" not in greeting:
                    raise RuntimeError("Unexpected QMP message before the greeting")
            else:
                raise TimeoutError("Timed out waiting for the QMP greeting")
            control.settimeout(5)
            for command in ("qmp_capabilities", "quit"):
                control.sendall((json.dumps({"execute": command}) + "\n").encode())
                while (line := stream.readline()):
                    reply = json.loads(line)
                    if "error" in reply:
                        raise RuntimeError(f"QMP {command} failed: {reply['error']}")
                    if "return" in reply:
                        break
                else:
                    if command != "quit":
                        raise RuntimeError("QMP disconnected during initialization")


class ConsolePipe:
    def __init__(self, process):
        self.stdout = process.stdout
        self.stdin = process.stdin
        os.set_blocking(self.stdout.fileno(), False)

    def recv(self, size):
        return os.read(self.stdout.fileno(), size)

    def sendall(self, data):
        self.stdin.write(data)
        self.stdin.flush()


def verify_console(run, connection, process, received, restored, journal_entries=None, timings=None,
                   *, verify_user_fault=False):
    def read():
        return drain_console(connection, received)

    def wait_for(marker, offset=0, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            transcript = read()
            if "ROBOT_KERNEL_FAULT " in transcript or process.poll() is not None:
                raise RuntimeError("Guest failed during console verification")
            if marker in transcript[offset:]:
                return transcript[offset:]
            select.select([connection.stdout], [], [], max(0, min(0.025, deadline - time.monotonic())))
        raise TimeoutError(f"Guest did not return {marker!r}")

    def command(line, marker="\nrobot> "):
        offset = len(read())
        connection.sendall((line + "\r").encode())
        return wait_for(marker, offset)

    def progress_readback():
        answer = command("status")
        counts = re.search(r"\nchecklist-progress (\d+)/(\d+)\n", answer)
        if counts is None:
            raise RuntimeError("Missing checklist progress in the guest workspace")
        return [int(counts[1]), int(counts[2])]

    ready = wait_for("\nrobot> ", timeout=20)
    if timings is not None:
        timings["console_ready_ms"] = (time.perf_counter_ns() - timings.pop("started_ns")) / 1_000_000
    if "ROBOT_USER_SYSCALL cpl=3\n" not in ready or "ROBOT_CONSOLE_READY\n" not in ready:
        raise RuntimeError("The console did not enter through a ring-3 syscall")
    if "ROBOT_STATE_DISK_READY\n" not in ready or "ROBOT_CHECKLIST_READY\n" not in ready:
        raise RuntimeError("The console failed to open the state disk")
    if timings is not None:
        start = time.perf_counter_ns()
        progress_readback()
        timings["journal_status_ms"] = (time.perf_counter_ns() - start) / 1_000_000
    if restored:
        if restored["task_line"] not in ready or f"\nresume: {restored['session']}\n" not in ready:
            raise RuntimeError("Startup did not restore the checklist and saved session")
        history = command("memory")
        if history.count(f"\nmemory: {restored['note']}\n") != 1:
            raise RuntimeError("Cold boot did not restore exactly one saved note")
        if progress_readback() != restored["checklist_progress"]:
            raise RuntimeError("Cold boot did not restore checklist progress")
        command("exit", "\nROBOT_USER_EXIT status=0\n")
        return {"startup_checklist": True, "session": True, "memory": True}

    if "\ncommands: help, echo TEXT, ticks, probe, exit\n" not in command("help"):
        raise RuntimeError("Console help did not list the built-in commands")
    nonce = run.name[-9:-1]
    for line, expected in (("echo " + nonce, f"\necho: {nonce}\n"), ("probe", "\nprobe: denied\n"),
                           ("unrecognized", "\nunknown command\n")):
        if expected not in command(line):
            raise RuntimeError(f"Console did not return {expected!r}")

    def tick_readback():
        answer = command("ticks", "\nrobot> ")
        result = re.search(r"\nticks: (\d+)\n", answer)
        if result is None:
            raise RuntimeError("Missing timer readback")
        return int(result[1])

    start = tick_readback()
    time.sleep(0.35)
    end = tick_readback()
    if end <= start:
        raise RuntimeError("The guest timer did not advance while waiting for console input")
    done_before, total_before = progress_readback()
    task, note, session = journal_entries or (f"Проверка {nonce}", f"Заметка {nonce}", f"Сессия {nonce}")
    for line in (f"task-add {task}", f"remember {note}", f"checkpoint {session}"):
        ack = re.search(r"\nsaved #(\d+)\n", command(line))
        if ack is None:
            raise RuntimeError("Guest did not confirm a durable journal write")
        if line.startswith("task-add "):
            task_id = ack[1]
            if f"\n[ ] #{task_id} {task}\n" not in command("checklist"):
                raise RuntimeError("New guest checklist item was not initially pending")
    if "\nsaved #" not in command(f"done {task_id}"):
        raise RuntimeError("Guest did not confirm a durable checklist completion")
    if "\nalready done\n" not in command(f"done {task_id}"):
        raise RuntimeError("Repeating checklist completion was not idempotent")
    checklist_progress = progress_readback()
    if checklist_progress != [done_before + 1, total_before + 1]:
        raise RuntimeError("Checklist totals did not match one new task and one completion")
    if verify_user_fault:
        saved = command("selftest-trap")
        if ("ROBOT_USER_CONSOLE_RESTART vector=6\n" not in saved
                or "ROBOT_USER_SYSCALL cpl=3\n" not in saved
                or "ROBOT_CONSOLE_READY\n" not in saved or "\nresume: " + session + "\n" not in saved):
            raise RuntimeError("The user console did not resume from the journal after its fault")
        if command("memory").count(f"\nmemory: {note}\n") != 1 or progress_readback() != checklist_progress:
            raise RuntimeError("User console restart lost a committed entry")
        if "\necho: restarted\n" not in command("echo restarted"):
            raise RuntimeError("The restarted user console did not execute a command")
        command("selftest-trap", "ROBOT_USER_FAULT_LIMIT vector=6\n")
        return {"ring": 3, "restarted": True, "service_after_restart": True,
                "committed_note_and_checklist": True, "second_fault_stopped": True}

    command("exit", "\nROBOT_USER_EXIT status=0\n")
    return {"ring": 3, "echo": nonce, "kernel_address_rejected": True,
            "timer_ticks": [start, end], "exit_status": 0, "note": note, "session": session,
            "task_line": f"\n[x] #{task_id} {task}\n", "checklist_progress": checklist_progress}


def boot(run, disk, state_disk, build_id, interactive, restored=None, accel="kvm", journal_entries=None, timings=None,
         *, verify_user_fault=False, sata_serial=None):
    vars_copy = run / "vars.fd"
    shutil.copyfile(FIRMWARE / "OVMF_VARS_4M.fd", vars_copy)
    monitor = run / "qmp.sock"
    signal_mode = "on" if interactive else "off"
    frontend = f"stdio,id=console,signal={signal_mode},logfile=serial.log"
    if sata_serial is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,20}", sata_serial):
        raise ValueError("Invalid virtual SATA serial")
    state_device = ("virtio-blk-pci,drive=state_disk,disable-modern=on" if sata_serial is None else
                    f"ide-hd,drive=state_disk,bus=ide.0,serial={sata_serial},logical_block_size=512")
    command = [
        "nice", "-n", "10", "qemu-system-x86_64", "-nodefaults",
        "-machine", f"q35,accel={accel}", "-cpu", "host" if accel == "kvm" else "max",
        "-smp", "1", "-m", str(GUEST_MEMORY_MIB),
        "-display", "none", "-monitor", "none", "-no-reboot",
        "-chardev", frontend,
        "-serial", "chardev:console",
        "-qmp", f"unix:{monitor.name},server=on,wait=off",
        "-drive", f"if=pflash,format=raw,readonly=on,file={FIRMWARE / 'OVMF_CODE_4M.fd'}",
        "-drive", "if=pflash,format=raw,file=vars.fd",
        "-drive", f"file={disk},if=none,id=boot_disk,format=raw,readonly=on",
        "-device", "virtio-blk-pci,drive=boot_disk,disable-legacy=on,bootindex=1",
        "-drive", f"file={str(state_disk).replace(',', ',,')},if=none,id=state_disk,format=raw,cache=writeback",
        "-device", state_device,
        "-nic", "none",
    ]
    (run / "qemu-command.json").write_text(json.dumps(command, indent=2) + "\n")
    if interactive:
        print("Guest console. Ctrl+C closes QEMU.", flush=True)
        try:
            subprocess.run(command, cwd=run, check=True)
        except KeyboardInterrupt:
            pass
        return None
    with (run / "qemu.log").open("w") as log:
        if timings is not None:
            timings["started_ns"] = time.perf_counter_ns()
        process = subprocess.Popen(command, cwd=run, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=log, start_new_session=os.environ.get("ROBOT_STUDIO_JOB") != "1")
        received = bytearray()
        try:
            connection = ConsolePipe(process)
            descriptors, pages = wait_for_kernel(process, build_id, connection, received)
            console = verify_console(run, connection, process, received, restored, journal_entries, timings,
                                     verify_user_fault=verify_user_fault)
            request_qemu_exit(monitor)
            if process.wait(timeout=8) != 0:
                raise RuntimeError("QEMU did not exit successfully after the boot check")
        finally:
            (run / "uart-received.log").write_bytes(received)
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            process.stdin.close()
            process.stdout.close()
    return descriptors, pages, console


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--interactive", action="store_true", help="Open a guest console in this terminal")
    mode.add_argument("--image-only", action="store_true", help="Build the x86-64 UEFI and state images")
    mode.add_argument("--grow-state", type=Path, help="Copy a legacy journal to a new 1024-record disk")
    mode.add_argument("--import-checklist", type=Path, help="Copy a saved disk and append a new checklist version")
    mode.add_argument("--compact-state", type=Path, help="Continue from a snapshot while preserving the original disk")
    parser.add_argument("--keep-notes", type=int, metavar="COUNT",
                        help="Recent notes to copy with --compact-state (default 64)")
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="kvm",
                        help="QEMU accelerator; TCG runs without /dev/kvm")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--instructions", type=Path, help="Seed a fresh disk with this Markdown checklist")
    source.add_argument("--state-disk", type=Path, help="Reopen an existing project run's state.img in the guest")
    source.add_argument("--prepared-vm", type=Path, help="Run virtual disks installed from a Robot X ISO")
    args = parser.parse_args()
    if (args.state_disk or args.prepared_vm) and not args.interactive:
        parser.error("Saved state and prepared VM disks require --interactive")
    if args.grow_state and args.instructions:
        parser.error("Growing a legacy disk preserves its checklist and notes")
    if args.import_checklist and not args.instructions:
        parser.error("Importing a checklist requires a new Markdown file via --instructions")
    if args.keep_notes is not None and not args.compact_state:
        parser.error("--keep-notes requires --compact-state")
    if args.keep_notes is not None and not 0 <= args.keep_notes <= STATE_SECTORS:
        parser.error(f"--keep-notes must be between 0 and {STATE_SECTORS}")
    if args.compact_state and (args.instructions or args.state_disk or args.prepared_vm):
        parser.error("--compact-state takes an existing journal without additional inputs")
    if os.uname().machine != "x86_64":
        raise RuntimeError("Building the guest image requires an x86-64 host")
    build_only = args.image_only or args.grow_state or args.import_checklist or args.compact_state
    if not build_only and args.accel == "kvm" and not os.access("/dev/kvm", os.R_OK | os.W_OK):
        raise RuntimeError("Running the smoke check requires accessible /dev/kvm")
    host_boot = Path("/proc/sys/kernel/random/boot_id")
    boot_id = host_boot.read_text()
    build_id, digests = source_identity()
    run = ROOT / ".runs" / datetime.now(timezone.utc).strftime("kernel-%Y%m%dT%H%M%S%fZ")
    run.mkdir(parents=True, mode=0o700)
    print(f"Kernel artifacts: {run}", flush=True)
    if args.grow_state or args.import_checklist or args.compact_state:
        state_disk = run / "state.img"
        if args.compact_state:
            source = project_state_path(args.compact_state)
            receipt = compact_disk(source, state_disk, args.keep_notes if args.keep_notes is not None else 64)
            receipt["source"] = str(source.relative_to(ROOT))
            receipt["snapshot_sha256"] = sha256(state_disk)
            (run / "compaction.json").write_text(json.dumps(receipt, indent=2) + "\n")
            print(f"Snapshot retains {receipt['snapshot_records']} of {receipt['source_records']} events.")
        elif args.import_checklist:
            revision = import_checklist(project_state_path(args.import_checklist), args.instructions, state_disk)
            print(f"Imported checklist revision: {revision}", flush=True)
        else:
            grow_state(args.grow_state, state_disk)
        print(f"Guest state disk: {state_disk}", flush=True)
        return
    if args.prepared_vm:
        bundle = args.prepared_vm.resolve()
        disk = bundle / "robot-kernel.img"
        state_disk = bundle / "state.img"
        marker = bundle / "vm-ready"
        if (bundle.parent != ROOT / ".runs" or not all(path.is_file() and not path.is_symlink()
                for path in (disk, state_disk, marker)) or state_disk.stat().st_size not in VALID_STATE_SIZES
                or sha256(disk) != marker.read_text().strip()):
            raise ValueError("Expected intact Robot X disks installed by build_iso.py --import-iso")
        print(f"Guest state disk: {state_disk}", flush=True)
        boot(run, disk, state_disk, build_id, True, accel=args.accel)
        return
    if args.state_disk:
        state_disk = project_state_path(args.state_disk)
    else:
        state_disk = run / "state.img"
        seed_state(state_disk, args.instructions or ROOT / "BOOT_CHECKLIST.md")
    print(f"Guest state disk: {state_disk}", flush=True)
    initial_state = sha256(state_disk)
    image, disk = build(run, build_id)
    if args.image_only:
        print(f"x86-64 UEFI boot disk: {disk}")
        return
    first_timing = {}
    result = boot(run, disk, state_disk, build_id, args.interactive, accel=args.accel, timings=first_timing)
    if result is None:
        return
    descriptors, pages, console = result
    saved_state = sha256(state_disk)
    if saved_state == initial_state:
        raise RuntimeError("Guest did not change the state disk")
    restart = run / "r"
    restart.mkdir()
    reboot_timing = {}
    _, _, recovered = boot(restart, disk, state_disk, build_id, False, console, accel=args.accel, timings=reboot_timing)
    if sha256(state_disk) != saved_state:
        raise RuntimeError("Read-only recovery unexpectedly changed the journal")
    if host_boot.read_text() != boot_id:
        raise RuntimeError("Host boot identifier changed during the guest test")
    receipt = {
        "result": "pass",
        "build_id": build_id,
        "source_sha256": digests,
        "uefi_executable": str(image),
        "uefi_sha256": sha256(image),
        "disk": str(disk),
        "disk_sha256": sha256(disk),
        "serial_log": str(run / "serial.log"),
        "console_readback": str(run / "uart-received.log"),
        "hypervisor": f"QEMU/{args.accel.upper()}, x86-64, OVMF",
        "guest_ram_mib": GUEST_MEMORY_MIB,
        "memory_descriptors": descriptors,
        "conventional_pages": pages,
        "uefi_services_exited": True,
        "private_kernel_stack_verified": True,
        "console": console,
        "console_elf": str(run / "console.elf"),
        "console_elf_sha256": sha256(run / "console.elf"),
        "state_disk": str(state_disk),
        "state_sha256_before": initial_state,
        "state_sha256_after": saved_state,
        "restart_console_readback": str(restart / "uart-received.log"),
        "cold_boot_recovery": recovered,
        "timing": {"first_boot": first_timing, "cold_reopen": reboot_timing},
        "host_boot_unchanged": True,
    }
    (run / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
