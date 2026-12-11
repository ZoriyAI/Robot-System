"""Build a bootable x86-64 robot disk and prove the UEFI-to-kernel handoff in QEMU."""

from argparse import ArgumentParser
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import time


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "kernel"
FIRMWARE = Path("/usr/share/OVMF")
GUEST_MEMORY_MIB = 256
STATE_SECTORS = 128
STATE_BYTES = STATE_SECTORS * 512
KERNEL_SOURCES = (
    "arch.c", "arch.h", "block.c", "block.h", "boot.h", "entry.S", "kernel.c", "memory.c", "memory.h",
    "traps.S", "uart.c", "uefi.c", "user_abi.h", "user_blob.S",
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
    records = []

    def add_record(kind, payload):
        if not 1 <= len(payload) <= 119 or any(byte < 32 or byte == 127 for byte in payload):
            raise ValueError("Checklist labels must contain 1–119 UTF-8 bytes without control characters")
        record = bytearray(struct.pack("<8sIIHBB", b"RBTLOG01", len(records) + 1, 0,
                                       len(payload), kind, 0))
        record.extend(payload.ljust(492, b"\0"))
        checksum = 2166136261
        for byte in record:
            checksum = ((checksum ^ byte) * 16777619) & 0xffffffff
        struct.pack_into("<I", record, 12, checksum)
        records.append(record)

    for number, line in enumerate(instructions.read_text().splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        match = re.fullmatch(r"- \[([ xX])\] (.+)", line)
        if not match:
            raise ValueError(f"{instructions}:{number}: expected '- [ ] Task' or '- [x] Task'")
        add_record(1, match[2].encode())
        if match[1] != " ":
            add_record(2, str(len(records)).encode())
    if len(records) > STATE_SECTORS:
        raise ValueError("Too many checklist records for the state disk")
    with path.open("xb") as stream:
        stream.write(b"".join(records))
        stream.truncate(STATE_BYTES)


def build(run, build_id):
    esp = run / "esp"
    image = esp / "EFI/BOOT/BOOTX64.EFI"
    image.parent.mkdir(parents=True)
    disk = run / "robot-kernel.img"
    with (run / "build.log").open("w") as log:
        def run_build(args):
            subprocess.run(args, stdout=log, stderr=log, check=True, cwd=run)

        run_build(["gcc", "-E", "-P", "-x", "c", "-I", str(SOURCE),
                   str(ROOT / "user/console.ld.S"), "-o", "console.ld"])
        run_build(["gcc", *COMPILE_FLAGS, "-I", str(SOURCE),
                   "-c", str(ROOT / "user/console.c"), "-o", "console.o"])
        run_build(["ld", "-nostdlib", "--no-undefined", "-T", "console.ld",
                   "-o", "console.elf", "console.o"])
        run_build(["objcopy", "-O", "binary", "console.elf", "console.bin"])
        objects = []
        for name in KERNEL_SOURCES:
            source = SOURCE / name
            if source.suffix not in (".c", ".S"):
                continue
            output = run / (source.stem + ".o")
            flags = COMPILE_FLAGS if source.suffix == ".c" else ()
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
        time.sleep(0.1)
    raise TimeoutError("Missing kernel boot marker; see serial.log and qemu.log")


def request_qemu_exit(monitor):
    with socket.socket(socket.AF_UNIX) as control:
        control.settimeout(5)
        control.connect(str(monitor))
        with control.makefile("rb") as stream:
            greeting = json.loads(stream.readline())
            if "QMP" not in greeting:
                raise RuntimeError("Invalid QMP greeting")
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


def verify_console(run, connection, process, received, restored):
    def read():
        return drain_console(connection, received)

    def wait_for(marker, offset=0):
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            transcript = read()
            if "ROBOT_KERNEL_FAULT " in transcript or process.poll() is not None:
                raise RuntimeError("Guest failed during console verification")
            if marker in transcript[offset:]:
                return transcript[offset:]
            time.sleep(0.025)
        raise TimeoutError(f"Guest did not return {marker!r}")

    def command(line, marker="\nrobot> "):
        offset = len(read())
        connection.sendall((line + "\r").encode())
        return wait_for(marker, offset)

    ready = wait_for("\nrobot> ")
    if "ROBOT_USER_SYSCALL cpl=3\n" not in ready or "ROBOT_CONSOLE_READY\n" not in ready:
        raise RuntimeError("The console did not enter through a ring-3 syscall")
    if "ROBOT_STATE_DISK_READY\n" not in ready or "ROBOT_CHECKLIST_READY\n" not in ready:
        raise RuntimeError("The console failed to open the state disk")
    if restored:
        if restored["task_line"] not in ready or f"\nresume: {restored['session']}\n" not in ready:
            raise RuntimeError("Startup did not restore the checklist and saved session")
        history = command("memory")
        if history.count(f"\nmemory: {restored['note']}\n") != 1:
            raise RuntimeError("Cold boot did not restore exactly one saved note")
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
    task = f"Проверка {nonce}"
    note = f"Заметка {nonce}"
    session = f"Сессия {nonce}"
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
    command("exit", "\nROBOT_USER_EXIT status=0\n")
    return {"ring": 3, "echo": nonce, "kernel_address_rejected": True,
            "timer_ticks": [start, end], "exit_status": 0, "note": note, "session": session,
            "task_line": f"\n[x] #{task_id} {task}\n"}


def boot(run, disk, state_disk, build_id, interactive, restored=None, accel="kvm"):
    vars_copy = run / "vars.fd"
    shutil.copyfile(FIRMWARE / "OVMF_VARS_4M.fd", vars_copy)
    monitor = run / "qmp.sock"
    signal_mode = "on" if interactive else "off"
    frontend = f"stdio,id=console,signal={signal_mode},logfile=serial.log"
    command = [
        "nice", "-n", "10", "qemu-system-x86_64", "-nodefaults",
        "-machine", f"q35,accel={accel}", "-cpu", "host" if accel == "kvm" else "max",
        "-smp", "1", "-m", str(GUEST_MEMORY_MIB),
        "-display", "none", "-monitor", "none", "-no-reboot",
        "-chardev", frontend,
        "-serial", "chardev:console",
        "-qmp", f"unix:{monitor},server=on,wait=off",
        "-drive", f"if=pflash,format=raw,readonly=on,file={FIRMWARE / 'OVMF_CODE_4M.fd'}",
        "-drive", "if=pflash,format=raw,file=vars.fd",
        "-drive", f"file={disk},if=none,id=boot_disk,format=raw,readonly=on",
        "-device", "virtio-blk-pci,drive=boot_disk,disable-legacy=on,bootindex=1",
        "-drive", f"file={str(state_disk).replace(',', ',,')},if=none,id=state_disk,format=raw,cache=writeback",
        "-device", "virtio-blk-pci,drive=state_disk,disable-modern=on",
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
        process = subprocess.Popen(command, cwd=run, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=log, start_new_session=True)
        received = bytearray()
        try:
            connection = ConsolePipe(process)
            descriptors, pages = wait_for_kernel(process, build_id, connection, received)
            console = verify_console(run, connection, process, received, restored)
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
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="kvm",
                        help="QEMU accelerator; TCG runs without /dev/kvm")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--instructions", type=Path, help="Seed a fresh disk with this Markdown checklist")
    source.add_argument("--state-disk", type=Path, help="Reopen an existing project run's state.img in the guest")
    source.add_argument("--prepared-vm", type=Path, help="Run virtual disks installed from a Robot X ISO")
    args = parser.parse_args()
    if (args.state_disk or args.prepared_vm) and not args.interactive:
        parser.error("Saved state and prepared VM disks require --interactive")
    if os.uname().machine != "x86_64":
        raise RuntimeError("Building the guest image requires an x86-64 host")
    if not args.image_only and args.accel == "kvm" and not os.access("/dev/kvm", os.R_OK | os.W_OK):
        raise RuntimeError("Running the smoke check requires accessible /dev/kvm")
    host_boot = Path("/proc/sys/kernel/random/boot_id")
    boot_id = host_boot.read_text()
    build_id, digests = source_identity()
    run = ROOT / ".runs" / datetime.now(timezone.utc).strftime("kernel-%Y%m%dT%H%M%S%fZ")
    run.mkdir(parents=True, mode=0o700)
    print(f"Kernel artifacts: {run}", flush=True)
    if args.prepared_vm:
        bundle = args.prepared_vm.resolve()
        disk = bundle / "robot-kernel.img"
        state_disk = bundle / "state.img"
        marker = bundle / "vm-ready"
        if (bundle.parent != ROOT / ".runs" or not all(path.is_file() and not path.is_symlink()
                for path in (disk, state_disk, marker)) or state_disk.stat().st_size != STATE_BYTES
                or sha256(disk) != marker.read_text().strip()):
            raise ValueError("Expected intact Robot X disks installed by build_iso.py --import-iso")
        print(f"Guest state disk: {state_disk}", flush=True)
        boot(run, disk, state_disk, build_id, True, accel=args.accel)
        return
    if args.state_disk:
        state_disk = args.state_disk.resolve()
        if (not state_disk.is_relative_to(ROOT / ".runs") or state_disk.name != "state.img"
                or not state_disk.is_file() or state_disk.stat().st_size != STATE_BYTES):
            raise ValueError("Expected a regular state.img of the correct size from a project run")
    else:
        state_disk = run / "state.img"
        seed_state(state_disk, args.instructions or ROOT / "BOOT_CHECKLIST.md")
    print(f"Guest state disk: {state_disk}", flush=True)
    initial_state = sha256(state_disk)
    image, disk = build(run, build_id)
    if args.image_only:
        print(f"x86-64 UEFI boot disk: {disk}")
        return
    result = boot(run, disk, state_disk, build_id, args.interactive, accel=args.accel)
    if result is None:
        return
    descriptors, pages, console = result
    saved_state = sha256(state_disk)
    if saved_state == initial_state:
        raise RuntimeError("Guest did not change the state disk")
    restart = run / "r"
    restart.mkdir()
    _, _, recovered = boot(restart, disk, state_disk, build_id, False, console, accel=args.accel)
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
        "host_boot_unchanged": True,
    }
    (run / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
