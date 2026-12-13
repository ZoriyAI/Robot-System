"""Build and run the Model Server VM without installing anything on the host."""

from contextlib import ExitStack
from datetime import datetime, timezone
from ipaddress import IPv4Address, IPv4Interface
from pathlib import Path
from urllib.request import urlopen
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import time
import webbrowser

from ubuntu_image import VMWARE_IMAGE, available_image, checked_image
from vm_smoke import IMAGE, ROOT

RUNS = ROOT / ".runs"
SOURCE = ROOT / "model_server"
PROFILE = re.compile(r"model-server-\d{8}T\d{12}Z")


def add_arguments(parser, positive):
    parser.add_argument("--ram-gib", type=positive, default=32)
    parser.add_argument("--vcpus", type=positive, default=4)
    parser.add_argument("--disk-gib", type=positive, default=96)
    parser.add_argument("--ubuntu-image", type=Path)
    parser.add_argument("--hypervisor", choices=("qemu", "vmware"), default="qemu",
                        help="Prepare a QEMU or VMware Workstation guest")
    parser.add_argument("--vm-name", help="Guest hostname, useful when preparing several Model Server guests")
    parser.add_argument("--vmware-network", choices=("nat", "bridged"), help="Workstation network (default: NAT)")
    parser.add_argument("--guest-ip", help="Static guest IPv4 address with prefix, for example 192.168.42.10/24")
    parser.add_argument("--guest-gateway", help="Gateway IPv4 address, used as DNS unless --guest-dns is supplied")
    parser.add_argument("--guest-dns", help="Static guest DNS server")
    parser.add_argument("--engine-archive", type=Path, help="Local copy of the pinned CPU archive")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--resume", type=Path, help="Resume an existing Model Server VM")
    modes.add_argument("--guest-install", action="store_true", help="Provision an already rented Ubuntu VM from inside it")
    parser.add_argument("--compact-guest", action="store_true", help="Allow an existing 16 GiB guest for small models")
    parser.add_argument("--compute", choices=("auto", "cpu", "gpu"), default="auto",
                        help="Choose accelerator detection for --guest-install")
    parser.add_argument("--run", action="store_true", help="Start the prepared QEMU VM")
    parser.add_argument("--open", action="store_true", help="Open the dashboard after a successful local boot")


def profile_dir(path):
    directory = path.resolve()
    if directory.parent != RUNS.resolve() or not PROFILE.fullmatch(directory.name):
        raise ValueError("Choose a Model Server run from this checkout's .runs directory.")
    if not (directory / "profile.json").is_file():
        raise ValueError("The saved Model Server profile is missing.")
    return directory


def call(*args, **kw):
    return subprocess.run(args, check=True, **kw)


def prepare(args):
    if args.ram_gib < 32 or args.disk_gib < 8:
        raise ValueError("Model Server requires 32 GiB RAM and at least 8 GiB guest disk.")
    name = args.vm_name or "robot-model-server"
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", name):
        raise ValueError("Choose a hostname with 1 to 63 lowercase letters, digits and interior hyphens.")
    vmware = args.hypervisor == "vmware"
    network = args.vmware_network or "nat"
    static_network = None
    mac = None
    if args.guest_ip:
        if not args.guest_gateway:
            raise ValueError("A static guest address also requires --guest-gateway.")
        address = IPv4Interface(args.guest_ip)
        gateway = IPv4Address(args.guest_gateway)
        dns = IPv4Address(args.guest_dns or args.guest_gateway)
        if gateway not in address.network or gateway in {address.ip, address.network.network_address,
                                                         address.network.broadcast_address}:
            raise ValueError("Choose a distinct gateway inside the guest subnet.")
        if address.ip in {address.network.network_address, address.network.broadcast_address}:
            raise ValueError("Choose a usable guest address inside the subnet.")
        tail = secrets.randbelow(1 << 22)
        mac = f"00:50:56:{tail >> 16:02x}:{(tail >> 8) & 255:02x}:{tail & 255:02x}"
        static_network = {"version": 2, "ethernets": {"cluster": {
            "match": {"macaddress": mac}, "dhcp4": False, "dhcp6": False, "accept-ra": False,
            "addresses": [str(address)], "routes": [{"to": "default", "via": str(gateway)}],
            "nameservers": {"addresses": [str(dns)]},
        }}}
    images = ROOT / ".images"
    default = images / "vmware" / VMWARE_IMAGE if vmware else images / IMAGE
    image = (args.ubuntu_image or available_image(default, RUNS)).resolve()
    if vmware and image.name != VMWARE_IMAGE:
        raise ValueError("VMware requires the standard Canonical Noble cloud image with SATA support.")
    digest = checked_image(image)
    when = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run = RUNS / f"model-server-{when}"
    run.mkdir(parents=True, mode=0o700)
    print(f"VM artifacts: {run}", flush=True)
    call("qemu-img", "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", str(image),
         str(run / "guest.qcow2"), f"{args.disk_gib}G")
    if vmware:
        call("qemu-img", "convert", "-f", "qcow2", "-O", "vmdk", "-o", "subformat=monolithicSparse",
             str(run / "guest.qcow2"), str(run / "guest.vmdk"))
    call("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "robot-model-server",
         "-f", str(run / "ssh-client"))
    seed = run / "seed"
    payload = seed / "payload"
    payload.mkdir(parents=True, mode=0o700)
    shutil.copytree(SOURCE, payload / "model_server", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    admin = secrets.token_urlsafe(32)
    (run / "admin.key").write_text(admin + "\n")
    (run / "admin.key").chmod(0o600)
    (payload / "admin.key").write_text(admin + "\n")
    (payload / "admin.key").chmod(0o600)
    archive = ""
    if args.engine_archive:
        shutil.copyfile(args.engine_archive, payload / "llama-cpu.tar.gz")
        archive = " --engine-archive /mnt/robot-model-seed/payload/llama-cpu.tar.gz"
    public = (run / "ssh-client.pub").read_text().strip()
    output = "/dev/ttyS0" if vmware else "/dev/virtio-ports/org.robot.model-server"
    commands = [
        "set -eu",
        f"exec > {output} 2>&1",
        "mkdir -p /mnt/robot-model-seed",
        'mount -o ro "$(blkid -L cidata)" /mnt/robot-model-seed',
        'printf "ROBOT_MODEL_HOST_KEY %s\\n" "$(ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub | cut -d\' \' -f2)"',
        "python3 -B /mnt/robot-model-seed/payload/model_server/install_guest.py "
        "--admin-key-file /mnt/robot-model-seed/payload/admin.key" + archive,
        "printf 'ROBOT_MODEL_DASHBOARD_READY\\n'",
    ]
    cloud = ["#cloud-config", "ssh_pwauth: false", "ssh_authorized_keys:",
             f"  - {json.dumps(public)}", "runcmd:",
             f"  - {json.dumps(['sh', '-c', '\n'.join(commands)])}"]
    (seed / "user-data").write_text("\n".join(cloud) + "\n")
    (seed / "meta-data").write_text(f"instance-id: {run.name}\nlocal-hostname: {name}\n")
    if static_network:
        (seed / "network-config").write_text(json.dumps(static_network, indent=2) + "\n")
    call("xorriso", "-as", "mkisofs", "-quiet", "-o", str(run / "seed.iso"), "-V", "cidata",
         "-rock", "-joliet", str(seed))
    info = {"profile": "model-server", "architecture": "x86_64", "ram_gib": args.ram_gib,
            "vcpus": args.vcpus, "disk_gib": args.disk_gib, "ubuntu_sha256": digest, "gpu_passthrough": False,
            "target_hypervisor": args.hypervisor, "hostname": name}
    if vmware:
        info["network_mode"] = network
        info["static_address"] = str(address) if static_network else None
        write_workstation(run, name, args.ram_gib, args.vcpus, network, mac)
    (run / "profile.json").write_text(json.dumps(info, indent=2) + "\n")
    return run


def write_workstation(run, name, ram_gib, vcpus, network, mac):
    fields = {
        ".encoding": "UTF-8", "config.version": "8", "virtualHW.version": "19",
        "displayName": name, "guestOS": "ubuntu-64", "firmware": "efi",
        "memsize": ram_gib * 1024, "numvcpus": vcpus,
        "sata0.present": "TRUE", "sata0:0.present": "TRUE", "sata0:0.fileName": "guest.vmdk",
        "sata0:1.present": "TRUE", "sata0:1.deviceType": "cdrom-image", "sata0:1.fileName": "seed.iso",
        "sata0:1.startConnected": "TRUE",
        "ethernet0.present": "TRUE", "ethernet0.virtualDev": "e1000e", "ethernet0.addressType": "generated",
        "ethernet0.connectionType": network, "ethernet0.startConnected": "TRUE",
        "serial0.present": "TRUE", "serial0.fileType": "file", "serial0.fileName": "vmware-serial.log",
    }
    if mac:
        fields.update({"ethernet0.addressType": "static", "ethernet0.address": mac})
    (run / "model-server.vmx").write_text("".join(f'{key} = "{value}"\n' for key, value in fields.items()))


def allocate_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for(check, process, duration, description):
    end = time.monotonic() + duration
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError(f"Process exited while waiting for {description}.")
        try:
            if value := check():
                return value
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
        time.sleep(0.7)
    raise RuntimeError(f"Timed out waiting for {description}.")


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=4)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=4)


def pin_host(run, port, expected, vm):
    def scanned():
        result = call("ssh-keyscan", "-t", "ed25519", "-T", "3", "-p", str(port), "127.0.0.1",
                      capture_output=True, text=True, timeout=5)
        return next((line for line in result.stdout.splitlines()
                     if line.split()[1:2] == ["ssh-ed25519"]), None)
    key = wait_for(scanned, vm, 30, "the SSH daemon")
    known = run / f"known-hosts-{port}"
    known.write_text(key + "\n")
    fingerprint = call("ssh-keygen", "-lf", str(known), capture_output=True, text=True).stdout.split()[1]
    if fingerprint != expected:
        raise RuntimeError("SSH host key differs from the VM boot channel.")
    return known


def launch(run, show):
    info = json.loads((run / "profile.json").read_text())
    if info.get("profile") != "model-server":
        raise ValueError("Expected a Model Server profile.")
    if info.get("target_hypervisor", "qemu") != "qemu":
        raise ValueError("Open the saved model-server.vmx in VMware Workstation.")
    ram, vcpus = info["ram_gib"], info["vcpus"]
    if not os.access("/dev/kvm", os.R_OK | os.W_OK) or vcpus > len(os.sched_getaffinity(0)):
        raise RuntimeError("Check /dev/kvm access and choose a VM vCPU count available on the host.")
    mem = re.search(r"^MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text(), re.M)
    if mem is None or int(mem[1]) < (ram + 8) * 1024**2:
        raise RuntimeError("Choose less RAM or free memory for the VM and the 8 GiB host reserve.")
    ssh_port, ui_port = allocate_port(), allocate_port()
    while ui_port == ssh_port:
        ui_port = allocate_port()
    with (run / "vm.lock").open("a") as lock:
        import fcntl
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("This saved virtual machine is already running.") from None
        with ExitStack() as stack:
            log = stack.enter_context((run / f"qemu-{ssh_port}.log").open("xb"))
            serial = run / f"serial-{ssh_port}.log"
            boot = run / f"boot-{ssh_port}.log"
            command = ["nice", "-n", "8", "qemu-system-x86_64", "-machine", "q35,accel=kvm", "-cpu", "host",
                       "-m", f"{ram}G", "-smp", str(vcpus), "-display", "none", "-monitor", "none",
                       "-boot", "strict=on", "-serial", f"file:{serial}", "-device", "virtio-rng-pci",
                       "-drive", f"file={run / 'guest.qcow2'},if=none,id=bootdisk,format=qcow2",
                       "-device", "virtio-blk-pci,drive=bootdisk,bootindex=0",
                       "-drive", f"file={run / 'seed.iso'},if=virtio,format=raw,readonly=on",
                       "-netdev", f"user,id=net0,hostfwd=tcp:127.0.0.1:{ssh_port}-:22",
                       "-device", "virtio-net-pci,netdev=net0", "-device", "virtio-serial-pci",
                       "-chardev", f"file,id=report,path={boot}",
                       "-device", "virtserialport,chardev=report,name=org.robot.model-server"]
            vm = subprocess.Popen(command, stdout=log, stderr=log)
            stack.callback(stop, vm)
            print("Booting the Model Server VM", flush=True)
            fingerprint = run / "guest-host-fingerprint"
            if fingerprint.is_file():
                expected = fingerprint.read_text().strip()
            else:
                def boot_fingerprint():
                    match = re.search(r"^ROBOT_MODEL_HOST_KEY (SHA256:[A-Za-z0-9+/]+)$",
                                      boot.read_text(errors="replace"), re.M)
                    return match[1] if match else None
                expected = wait_for(boot_fingerprint, vm, 160, "Ubuntu boot and host identity")
            known = pin_host(run, ssh_port, expected, vm)
            fingerprint.write_text(expected + "\n")
            ssh = ["ssh", "-F", "/dev/null", "-i", str(run / "ssh-client"), "-o", "BatchMode=yes",
                   "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
                   "-o", f"UserKnownHostsFile={known}", "-o", "ConnectTimeout=5", "-p", str(ssh_port)]
            remote = "ubuntu@127.0.0.1"
            tunnel = subprocess.Popen(ssh + ["-N", "-o", "ExitOnForwardFailure=yes",
                                              "-L", f"127.0.0.1:{ui_port}:127.0.0.1:8788", remote],
                                      stdin=subprocess.DEVNULL, stdout=log, stderr=log)
            stack.callback(stop, tunnel)
            url = f"http://127.0.0.1:{ui_port}"
            print("SSH identity verified. Waiting for the guest dashboard", flush=True)

            def ready():
                with urlopen(url + "/health", timeout=1) as reply:
                    return json.load(reply).get("status") == "ok"
            wait_for(ready, tunnel, 430, f"guest setup. Check {boot}")
            print(f"Model Server address: {url}", flush=True)
            print(f"Dashboard access key file: {run / 'admin.key'}", flush=True)
            if show:
                webbrowser.open(url + "/#access=" + (run / "admin.key").read_text().strip())
            try:
                while vm.poll() is None:
                    if tunnel.poll() is not None:
                        raise RuntimeError("The SSH tunnel exited. Resume the saved VM to reconnect.")
                    time.sleep(0.6)
            except KeyboardInterrupt:
                subprocess.run(ssh + [remote, "sudo -n systemctl poweroff"], check=False, timeout=8,
                               stdout=log, stderr=log)
                try:
                    vm.wait(timeout=14)
                except subprocess.TimeoutExpired:
                    pass


def execute(args):
    if args.compact_guest and not args.guest_install:
        raise ValueError("--compact-guest requires --guest-install inside an existing Ubuntu VM.")
    if args.compute != "auto" and not args.guest_install:
        raise ValueError("--compute requires --guest-install inside an existing Ubuntu VM.")
    network_options = (args.vmware_network, args.guest_ip, args.guest_gateway, args.guest_dns)
    if args.hypervisor != "vmware" and any(network_options):
        raise ValueError("Workstation network settings require --hypervisor vmware.")
    if (args.guest_gateway or args.guest_dns) and not args.guest_ip:
        raise ValueError("Supply --guest-ip with a static gateway or DNS server.")
    if args.hypervisor == "vmware" and (args.run or args.open or args.resume or args.guest_install):
        raise ValueError("Prepare the VMware profile, then boot its model-server.vmx in Workstation.")
    if args.guest_install:
        import sys
        command = [sys.executable, "-B", str(SOURCE / "install_guest.py")]
        if args.engine_archive:
            command += ["--engine-archive", str(args.engine_archive)]
        if args.compact_guest:
            command.append("--compact-guest")
        command += ["--compute", args.compute]
        call(*command)
        return
    run = profile_dir(args.resume) if args.resume else prepare(args)
    if args.run or args.resume:
        if args.resume:
            print(f"VM artifacts: {run}", flush=True)
        launch(run, args.open)
    elif args.hypervisor == "vmware":
        print(f"VMware Workstation {args.vmware_network or 'nat'} profile: {run / 'model-server.vmx'}", flush=True)
    else:
        print(f"To boot this VM: python3 -B install.py model-server --resume {run}", flush=True)
