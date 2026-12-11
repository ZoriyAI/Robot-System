"""Prepare either Robot X or an x86-64 Ubuntu CPU training VM without host installation."""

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

from vm_smoke import FIRMWARE, IMAGE, ROOT, checked_image

DEFAULT_RAM_GIB = 30
DEFAULT_VCPUS = 4
DEFAULT_DISK_GIB = 32
VMWARE_IMAGE = "noble-server-cloudimg-amd64.img"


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


def prepare_training(args):
    if args.ram_gib < 2:
        raise ValueError("training-vm requires at least 2 GiB")
    if args.disk_gib < 4:
        raise ValueError("training-vm requires at least 4 GiB of guest disk space")
    if args.run and args.vcpus > len(os.sched_getaffinity(0)):
        raise ValueError("requested vCPUs exceed the CPUs available to this process")
    if bool(args.finetune) != bool(args.model):
        raise ValueError("--finetune and --model must be supplied together")
    if args.run_timeout_seconds is not None and not args.run:
        raise ValueError("--run-timeout-seconds requires --run")
    if args.run and not (args.finetune or args.lora_payload):
        raise ValueError("--run requires a LoRA payload or a CPU-only --finetune binary and --model")
    paths = [path for path in (args.finetune, args.model, args.ssh_key, args.lora_payload) if path]
    if any(not path.is_file() for path in paths):
        raise ValueError("input paths must be regular files")
    if args.run:
        if not os.access("/dev/kvm", os.R_OK | os.W_OK):
            raise RuntimeError("QEMU benchmark requires accessible /dev/kvm")
        available = re.search(r"^MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text(), re.M)
        if available is None or int(available[1]) < (args.ram_gib + 2) * 1024**2:
            raise RuntimeError("requested RAM plus a 2 GiB host reserve exceeds current available memory")
    vmware = args.hypervisor == "vmware"
    images = ROOT / ".images"
    image = args.ubuntu_image or (images / "vmware" / VMWARE_IMAGE if vmware else images / IMAGE)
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
    if args.finetune or args.lora_payload:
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
    if args.run:
        info["run_timeout_seconds"] = args.run_timeout_seconds or (720 if args.lora_payload else 240)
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


def run_benchmark(run, info):
    shutil.copyfile(FIRMWARE / "OVMF_VARS_4M.fd", run / "vars.fd")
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
               "-drive", f"if=pflash,format=raw,readonly=on,file={FIRMWARE / 'OVMF_CODE_4M.fd'}",
               "-drive", "if=pflash,format=raw,file=vars.fd",
               *training_drives(info.get("storage_transport") == "ahci")]
    (run / "qemu-command.json").write_text(json.dumps(command, indent=2) + "\n")
    with (run / "qemu.log").open("w") as log:
        subprocess.run(command, cwd=run, stdout=log, stderr=log, check=True,
                       timeout=info.get("run_timeout_seconds", 720 if lora else 240))
    readback = run / "training-result.log"
    serial = readback.read_text(errors="replace")
    ram = re.search(r"ROBOT_CPU_RAM_KIB=(\d+)", serial)
    if ram is None:
        raise RuntimeError(f"Guest did not report RAM. See {readback} and serial.log")
    result = {**info, "hypervisor": "QEMU/KVM", "guest_ram_kib": int(ram[1]), "result": "pass"}
    result.update(read_lora(serial, readback) if lora else read_full_tune(run, serial, readback))
    (run / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


def training_drives(sata):
    disks = [
        ("training.vmdk", "vmdk", False),
        ("seed.iso", "raw", True),
        ("cpu.iso", "raw", True),
    ]
    command = []
    for index, (name, fmt, read_only) in enumerate(disks):
        backend = f"file={name},format={fmt}" + (",readonly=on" if read_only else "")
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
    guest.add_argument("--model", type=Path, help="GGUF supported for training by the supplied executable")
    guest.add_argument("--run", action="store_true", help="Run the training proof in QEMU/KVM")
    guest.add_argument("--run-timeout-seconds", type=positive,
                       help="Explicit maximum VM run duration, including boot (LoRA default: 720 s)")
    args = parser.parse_args()
    if platform.machine() != "x86_64":
        parser.error("x86-64 host required")
    if args.profile == "robot-x":
        command = [sys.executable, "-B", str(ROOT / "boot_kernel.py"), "--image-only"]
        if args.instructions:
            command.extend(["--instructions", str(args.instructions)])
        subprocess.run(command, check=True)
    else:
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
