"""Prepare Robot X, a CPU training VM, or a CPU Model Server on x86-64."""

import argparse
from datetime import datetime, timezone
from errno import EXDEV
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from qemu_firmware import require_firmware
from ubuntu_image import VMWARE_IMAGE, available_image, checked_image
from vm_smoke import IMAGE, ROOT
import model_server_vm

DEFAULT_RAM_GIB = 30
DEFAULT_VCPUS = 4
DEFAULT_DISK_GIB = 32
TRAINING_PROFILE = re.compile(r"training-\d{8}T\d{12}Z")


def positive(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def make_iso(run, name, volume, *files):
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-o", str(run / name),
                    "-V", volume, "-rock", "-joliet", *map(str, files)], check=True)


def require_training_capacity(ram_gib, vcpus):
    if vcpus > len(os.sched_getaffinity(0)):
        raise ValueError("requested vCPUs exceed the CPUs available to this process")
    if not os.access("/dev/kvm", os.R_OK | os.W_OK):
        raise RuntimeError("QEMU benchmark requires accessible /dev/kvm")
    available = re.search(r"^MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text(), re.M)
    if available is None or int(available[1]) < (ram_gib + 2) * 1024**2:
        raise RuntimeError("requested RAM plus a 2 GiB host reserve exceeds current available memory")


def training_profile(path):
    run = path.resolve()
    if run.parent != ROOT / ".runs" or not TRAINING_PROFILE.fullmatch(run.name):
        raise ValueError("Select a saved Training VM profile from this project.")
    for name in ("profile.json", "training.vmdk", "seed.iso", "cpu.iso"):
        artifact = run / name
        if not artifact.is_file() or artifact.is_symlink():
            raise ValueError("The selected Training VM is missing an intact profile artifact.")
    info = json.loads((run / "profile.json").read_text())
    if info.get("workload") != "cpu-lora" or not 1 <= info.get("checkpoint_every", 0) <= 10_000:
        raise ValueError("Choose a QEMU Training VM that was created with checkpointing enabled.")
    return run, info


def saved_training(identifier):
    if not isinstance(identifier, str) or not TRAINING_PROFILE.fullmatch(identifier):
        raise ValueError("Select a saved Training VM.")
    run, info = training_profile(ROOT / ".runs" / identifier)
    if (run / "result.json").exists():
        raise ValueError("This Training VM has a completed result.")
    return run, info


def checkpoint_payload(path):
    """Identify an offline ISO that contains the checkpoint-aware trainer."""
    if not path or not Path(path).is_file():
        return False
    try:
        result = subprocess.run(["xorriso", "-report_about", "FAILURE", "-indev", f"stdio:{path}",
                                 "-find", "/lora_checkpoint.py", "-type", "f", "-exec", "echo", "--"],
                                capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and result.stdout.strip() == "'/lora_checkpoint.py'"


def checkpoint_cloud(interval):
    script = (ROOT / "training" / "checkpoint_boot.sh").read_text().splitlines()
    return [
        "write_files:",
        "  - path: /var/lib/cloud/scripts/per-boot/robot-training",
        "    permissions: '0700'",
        "    content: |",
        *("      " + line for line in script),
        "  - path: /etc/robot-training-checkpoint-interval",
        "    permissions: '0600'",
        f"    content: '{interval}'",
    ]


def prepare_training(args):
    if args.ram_gib < 2:
        raise ValueError("training-vm requires at least 2 GiB")
    if args.disk_gib < 4:
        raise ValueError("training-vm requires at least 4 GiB of guest disk space")
    if args.checkpoint_every and (args.hypervisor != "qemu" or not args.lora_payload or not args.run
                                  or not 1 <= args.checkpoint_every <= 10_000):
        raise ValueError("Checkpointing requires a running QEMU LoRA VM and an interval from 1 to 10000.")
    if bool(args.finetune) != bool(args.model):
        raise ValueError("--finetune and --model must be supplied together")
    if args.run and not (args.finetune or args.lora_payload):
        raise ValueError("--run requires a LoRA payload or a CPU-only --finetune binary and --model")
    paths = [path for path in (args.finetune, args.model, args.ssh_key, args.lora_payload) if path]
    if any(not path.is_file() for path in paths):
        raise ValueError("input paths must be regular files")
    if args.checkpoint_every and not checkpoint_payload(args.lora_payload):
        raise ValueError("Rebuild the offline LoRA ISO with this release of training/prepare_lora.py to use checkpoints.")
    if args.run:
        require_training_capacity(args.ram_gib, args.vcpus)
    vmware = args.hypervisor == "vmware"
    images = ROOT / ".images"
    default = images / "vmware" / VMWARE_IMAGE if vmware else images / IMAGE
    image = args.ubuntu_image or available_image(default, ROOT / ".runs")
    if not image.is_file():
        raise ValueError(f"Ubuntu cloud image not found: {image}")
    if vmware and image.name == IMAGE:
        raise ValueError("The standard Ubuntu cloud image with initramfs is required for VMware SATA")
    base_sha = checked_image(image)
    run = ROOT / ".runs" / datetime.now(timezone.utc).strftime("training-%Y%m%dT%H%M%S%fZ")
    run.mkdir(parents=True, mode=0o700)
    print(f"VM artifacts: {run}", flush=True)
    staging_disk = run / "training-source.qcow2"
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2",
                    "-b", str(image.resolve()), str(staging_disk), f"{args.disk_gib}G"],
                   check=True)
    target = run / "training.vmdk"
    subprocess.run(["qemu-img", "convert", "-f", "qcow2", "-O", "vmdk",
                    "-o", "subformat=monolithicSparse", str(staging_disk), str(target)], check=True)
    cloud = ["#cloud-config", "ssh_pwauth: false"]
    if args.ssh_key:
        public_key = args.ssh_key.read_text().strip()
        if "\n" in public_key or not public_key.startswith(("ssh-ed25519 ", "ssh-rsa ", "ecdsa-sha2-")):
            raise ValueError("expected one OpenSSH public key line")
        cloud.extend(["ssh_authorized_keys:", f"  - {json.dumps(public_key)}"])
    if args.finetune:
        payload = run / "cpu-payload"
        payload.mkdir()
        shutil.copyfile(args.finetune, payload / "llama-finetune")
        shutil.copyfile(args.model, payload / "model.gguf")
        for name in ("benchmark.sh", "corpus.txt"):
            shutil.copyfile(ROOT / "training" / name, payload / name)
        make_iso(run, "cpu.iso", "ROBOTCPU", payload)
    if args.lora_payload:
        # Keep the portable staged ISO a regular file without repeatedly copying it.
        try:
            os.link(args.lora_payload.resolve(), run / "cpu.iso")
        except OSError as error:
            if error.errno != EXDEV:
                raise
            shutil.copyfile(args.lora_payload, run / "cpu.iso")
    if args.checkpoint_every:
        cloud.extend(checkpoint_cloud(args.checkpoint_every))
    elif args.finetune or args.lora_payload:
        benchmark = "benchmark_lora.sh" if args.lora_payload else "benchmark.sh"
        cloud.extend([
            "runcmd:",
            "  - [udevadm, settle, '--timeout=30']",
            "  - [mkdir, -p, /mnt/robot-cpu]",
            "  - [mount, -o, ro, /dev/disk/by-label/ROBOTCPU, /mnt/robot-cpu]",
            "  - [sh, -c, 'out=/dev/virtio-ports/org.robot.training; test -c \"$out\" || out=/dev/ttyS0; "
            f"sh /mnt/robot-cpu/{benchmark} /mnt/robot-cpu > \"$out\" 2>&1']",
        ])
        if args.run:
            cloud.extend(["power_state:", "  mode: poweroff", "  delay: now",
                          "  timeout: 60", "  condition: true"])
    (run / "meta-data").write_text(f"instance-id: {run.name}\nlocal-hostname: robot-training\n")
    (run / "user-data").write_text("\n".join(cloud) + "\n")
    make_iso(run, "seed.iso", "cidata", run / "user-data", run / "meta-data")
    if vmware:
        write_vmx(run, args, target.name)
    info = {"architecture": "x86_64", "profile": "training-vm", "ram_gib": args.ram_gib,
            "vcpus": args.vcpus, "disk_gib": args.disk_gib, "ubuntu_sha256": base_sha,
            "target_hypervisor": args.hypervisor, "gpu_passthrough": False}
    if args.lora_payload:
        info["workload"] = "cpu-lora"
        info["payload_sha256"] = digest(run / "cpu.iso")
    if args.checkpoint_every:
        info["checkpoint_every"] = args.checkpoint_every
    if vmware:
        info["storage_transport"] = "ahci"
    (run / "profile.json").write_text(json.dumps(info, indent=2) + "\n")
    if args.run:
        run_benchmark(run, info)
    return run


def write_vmx(run, args, disk_name):
    vmx = {
        ".encoding": "UTF-8", "config.version": "8", "virtualHW.version": "19",
        "displayName": "Robot-System Training", "guestOS": "ubuntu-64", "firmware": "efi",
        "numvcpus": args.vcpus, "memsize": args.ram_gib * 1024,
        "ethernet0.present": "TRUE", "ethernet0.connectionType": "nat", "ethernet0.virtualDev": "e1000e",
        "sata0.present": "TRUE", "sata0:0.present": "TRUE", "sata0:0.fileName": disk_name,
        "sata0:1.present": "TRUE", "sata0:1.deviceType": "cdrom-image", "sata0:1.fileName": "seed.iso",
        "serial0.present": "TRUE", "serial0.fileType": "file", "serial0.fileName": "vmware-serial.log",
        "guestinfo.profile": "cpu-training",
    }
    if args.finetune or args.lora_payload:
        vmx.update({"sata0:2.present": "TRUE", "sata0:2.deviceType": "cdrom-image", "sata0:2.fileName": "cpu.iso"})
    (run / "training.vmx").write_text("".join(f'{key} = "{value}"\n' for key, value in vmx.items()))


def run_benchmark(run, info, *, resume=False):
    checkpointed = bool(info.get("checkpoint_every"))
    if checkpointed:
        attempt = run / datetime.now(timezone.utc).strftime("attempt-%Y%m%dT%H%M%S%fZ")
        attempt.mkdir(mode=0o700)
        print(f"Training attempt artifacts: {attempt}", flush=True)
    else:
        attempt = run
    firmware_drives = require_firmware().drives(attempt)
    lora = info.get("workload") == "cpu-lora"
    # The offline payload still uses DHCP so Ubuntu's network-online target is reached.
    network = "user,restrict=on,model=virtio-net-pci" if lora else "user,model=virtio-net-pci"
    command = ["nice", "-n", "10", "qemu-system-x86_64", "-machine", "q35,accel=kvm",
               "-cpu", "host", "-smp", str(info["vcpus"]), "-m", f'{info["ram_gib"]}G',
               "-display", "none", "-monitor", "none", "-vga", "none", "-no-reboot",
               "-serial", "file:serial.log", "-nic", network,
               "-device", "virtio-serial-pci",
               "-chardev", "file,id=training,path=training-result.log",
               "-device", "virtserialport,chardev=training,name=org.robot.training",
               *firmware_drives,
               *training_drives(info.get("storage_transport") == "ahci", run if checkpointed else None)]
    if checkpointed:
        command += ["-smbios", f"type=1,serial=robot-training-{'resume' if resume else 'start'}"]
    (attempt / "qemu-command.json").write_text(json.dumps(command, indent=2) + "\n")
    with (attempt / "qemu.log").open("w") as log:
        subprocess.run(command, cwd=attempt, stdout=log, stderr=log, check=True,
                       timeout=None if checkpointed else 720 if lora else 240)
    readback = attempt / "training-result.log"
    serial = readback.read_text(errors="replace")
    ram = re.search(r"ROBOT_CPU_RAM_KIB=(\d+)", serial)
    if ram is None:
        raise RuntimeError(f"Guest did not report RAM. See {readback} and serial.log")
    result = {**info, "hypervisor": "QEMU/KVM", "guest_ram_kib": int(ram[1]), "result": "pass"}
    result.update(read_lora(serial, readback) if lora else read_full_tune(run, serial, readback))
    (attempt / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    if checkpointed:
        (run / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def training_drives(sata, folder=None):
    disks = [
        ("training.vmdk", "vmdk", False),
        ("seed.iso", "raw", True),
        ("cpu.iso", "raw", True),
    ]
    command = []
    for index, (name, fmt, read_only) in enumerate(disks):
        file = str(folder / name).replace(",", ",,") if folder else name
        backend = f"file={file},format={fmt}" + (",readonly=on" if read_only else "")
        if sata:
            backend += f",if=none,id=training_disk_{index}"
            device = "ide-cd" if read_only else "ide-hd"
            command.extend(["-drive", backend, "-device", f"{device},drive=training_disk_{index},bus=ide.{index}"])
        else:
            command.extend(["-drive", backend + ",if=virtio"])
    return command


def read_full_tune(run, serial, readback):
    match = re.search(r"ROBOT_CPU_RESULT elapsed_ms=(\d+) input_sha256=([0-9a-f]{64}) "
                      r"output_sha256=([0-9a-f]{64}) peak_rss_kib=(\d+)", serial)
    if match is None or match[2] == match[3]:
        raise RuntimeError(f"CPU training benchmark did not complete. See {readback} and serial.log")
    if match[2] != digest(run / "cpu-payload/model.gguf"):
        raise RuntimeError("guest training used an unexpected input model")
    elapsed, input_sha, output_sha, peak_rss = match.groups()
    return {"elapsed_ms": int(elapsed), "model_input_sha256": input_sha,
            "model_output_sha256": output_sha, "trainer_peak_rss_kib": int(peak_rss)}


def read_lora(serial, readback):
    matches = re.findall(r"^ROBOT_LORA_RESULT ({.+})\s*$", serial, re.MULTILINE)
    if len(matches) != 1:
        raise RuntimeError(f"LoRA benchmark did not complete. See {readback} and serial.log")
    result = json.loads(matches[0])
    if not result["adapter_reloaded"] or not all(result[key] > 0 for key in ("steps", "elapsed_ms", "peak_rss_kib")):
        raise RuntimeError(f"LoRA benchmark returned an invalid receipt. See {readback}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = parser.add_subparsers(dest="profile", required=True)
    robot = profiles.add_parser("robot-x", help="Build Robot X UEFI and state disks")
    robot.add_argument("--instructions", type=Path)
    guest = profiles.add_parser("training-vm", help="Prepare an Ubuntu x86-64 CPU training VM")
    guest.add_argument("--ram-gib", type=positive, default=DEFAULT_RAM_GIB, help="guest RAM in GiB (default: 30)")
    guest.add_argument("--vcpus", type=positive, default=DEFAULT_VCPUS, help="virtual CPU count (default: 4)")
    guest.add_argument("--disk-gib", type=positive, default=DEFAULT_DISK_GIB,
                       help="sparse guest disk capacity (default: 32 GiB)")
    guest.add_argument("--hypervisor", choices=("qemu", "vmware"), default="qemu",
                       help="Target profile. VMware uses the standard image and AHCI")
    guest.add_argument("--ubuntu-image", type=Path, help="Override the profile's Ubuntu cloud image")
    guest.add_argument("--ssh-key", type=Path, help="Optional OpenSSH public key for the default Ubuntu account")
    workloads = guest.add_mutually_exclusive_group()
    workloads.add_argument("--finetune", type=Path,
                           help="Standalone CPU-only llama-finetune executable for Linux x86-64")
    workloads.add_argument("--lora-payload", type=Path, help="Offline CPU LoRA ISO built by training/prepare_lora.py")
    workloads.add_argument("--resume", type=Path, help="Continue an interrupted local QEMU LoRA training VM")
    guest.add_argument("--model", type=Path, help="GGUF supported for training by the supplied executable")
    guest.add_argument("--run", action="store_true", help="Run the training proof in QEMU/KVM")
    guest.add_argument("--checkpoint-every", type=positive, default=0, help="Save a resumable checkpoint every N LoRA steps")
    server = profiles.add_parser("model-server", help="Prepare a CPU Model Server VM with at least 32 GiB RAM")
    model_server_vm.add_arguments(server, positive)
    agent = profiles.add_parser("agent-node", help="Open the setup panel for an OpenCode Agent Node on Linux")
    agent.add_argument("--state", type=Path, help="Private workspace for the Agent Node")
    agent.add_argument("--port", type=int, default=0, help="Studio loopback port")
    agent.add_argument("--open", action="store_true", help="Open Viewfinder Studio in the default browser")
    args = parser.parse_args()
    if platform.machine() != "x86_64":
        parser.error("x86-64 host required")
    if args.profile == "robot-x":
        command = [sys.executable, "-B", str(ROOT / "boot_kernel.py"), "--image-only"]
        if args.instructions:
            command.extend(["--instructions", str(args.instructions)])
        subprocess.run(command, check=True)
    elif args.profile == "model-server":
        model_server_vm.execute(args)
    elif args.profile == "agent-node":
        command = [sys.executable, "-B", str(ROOT / "studio.py"), "--port", str(args.port)]
        if args.state:
            command.extend(("--agent-state", str(args.state)))
        if args.open:
            command.append("--open")
        subprocess.run(command, check=True)
    else:
        if args.resume:
            run, info = training_profile(args.resume)
            if (run / "result.json").is_file():
                raise ValueError("The selected Training VM already has a completed result.")
            require_training_capacity(info["ram_gib"], info["vcpus"])
            if digest(run / "cpu.iso") != info["payload_sha256"]:
                raise ValueError("The offline training payload differs from the saved profile.")
            print(f"VM artifacts: {run}", flush=True)
            run_benchmark(run, info, resume=True)
            return
        run = prepare_training(args)
        if args.hypervisor == "vmware":
            print(f"VMware Workstation profile: {run / 'training.vmx'}")
        else:
            print(f"QEMU disk: {run / 'training.vmdk'}. Use --run to execute the chosen workload.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
