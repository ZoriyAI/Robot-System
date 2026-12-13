"""Install Model Server into a dedicated Ubuntu 24.04 VM."""

from pathlib import Path
from urllib.request import urlopen
import argparse
import grp
import hashlib
import os
import platform
import pwd
import re
import secrets
import shutil
import subprocess
import tarfile
import tempfile

SOURCE = Path(__file__).resolve().parent
APP = Path("/opt/robot-model-server")
DATA = Path("/var/lib/robot-model-server")
USER = "robot-model"
VERSION = "b13171"
ARCHIVE_SHA256 = "9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b"
DOWNLOAD = f"https://github.com/ggml-org/llama.cpp/releases/download/{VERSION}/llama-{VERSION}-bin-ubuntu-x64.tar.gz"
FILES = ("runtime.py", "bench.py", "common.py", "engine.py", "library.py", "hub_import.py", "capacity.py", "traffic.py",
         "catalog.json", "dashboard.html", "dashboard.css", "dashboard.js", "history.py")
SYSTEMD = Path("/etc/systemd/system")
DASHBOARD = "robot-model-dashboard.service"
ENGINE = "robot-model-engine.service"

DASHBOARD_UNIT = """[Unit]
Description=Robot-System Model Server dashboard
After=network-online.target
Wants=network-online.target

[Service]
Type=exec
User=robot-model
Group=robot-model
UMask=0077
ExecStart=/usr/bin/python3 -B /opt/robot-model-server/runtime.py serve
Restart=on-failure
RestartSec=2
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/var/lib/robot-model-server -/run/sudo

[Install]
WantedBy=multi-user.target
"""
ENGINE_UNIT = """[Unit]
Description=Robot-System single CPU inference engine

[Service]
Type=exec
User=robot-model
Group=robot-model
UMask=0077
ExecStart=/usr/bin/python3 -B /opt/robot-model-server/runtime.py engine
KillMode=control-group
TimeoutStopSec=14
Restart=no
MemoryAccounting=yes
MemoryHigh=82%
MemoryMax=85%
MemorySwapMax=0
OOMPolicy=kill
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
NoNewPrivileges=true
CapabilityBoundingSet=
"""


def run(*words, timeout=120):
    subprocess.run(words, check=True, timeout=timeout)


def guard(compact_guest=False):
    os_release = Path("/etc/os-release").read_text()
    if os.geteuid() != 0 or platform.machine() != "x86_64":
        raise ValueError("Run inside the target Ubuntu x86-64 VM as root.")
    if (re.search(r"^ID=ubuntu$", os_release, re.M) is None or
            re.search(r'^VERSION_ID="?24\.04"?$', os_release, re.M) is None):
        raise ValueError("Model Server currently targets Ubuntu 24.04.")
    if subprocess.run(["systemd-detect-virt", "--vm", "--quiet"], timeout=5).returncode:
        raise ValueError("Model Server installs only inside an identified VM.")
    mem = re.search(r"^MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text(), re.M)
    minimum_gib = 16 if compact_guest else 32
    if mem is None or int(mem[1]) < (minimum_gib - 1) * 1024**2:
        raise ValueError(f"Select a VM with at least {minimum_gib} GiB of provisioned RAM.")
    if "memory" not in Path("/sys/fs/cgroup/cgroup.controllers").read_text().split():
        raise ValueError("The target guest must expose cgroup v2 memory controls.")
    for unit in (DASHBOARD, ENGINE):
        if subprocess.run(["systemctl", "is-active", "--quiet", unit], timeout=8).returncode == 0:
            raise ValueError("Stop the existing Model Server services in the guest before reinstalling.")


def obtain(override, work):
    if override:
        path = override.resolve()
    else:
        path = work / "llama-cpu.tar.gz"
        print(f"Downloading llama.cpp CPU {VERSION}", flush=True)
        with urlopen(DOWNLOAD, timeout=50) as source, path.open("xb") as output:
            size = 0
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                if size > 64 * 1024**2:
                    raise ValueError("Unexpected llama.cpp archive size.")
                output.write(chunk)
    with path.open("rb") as source:
        actual = hashlib.file_digest(source, "sha256").hexdigest()
    if actual != ARCHIVE_SHA256:
        raise ValueError("The llama.cpp archive does not match the pinned SHA-256.")
    return path


def engine(archive, work):
    unpacked = work / "unpacked"
    unpacked.mkdir()
    with tarfile.open(archive) as source:
        source.extractall(unpacked, filter="data")
    binary = next(unpacked.rglob("llama-server"), None)
    if not binary or not (binary.parent / "llama-bench").is_file():
        raise ValueError("Expected llama-server and llama-bench in the CPU archive.")
    dependency = subprocess.run(["ldd", str(binary)], text=True, capture_output=True,
                                env={**os.environ, "LD_LIBRARY_PATH": str(binary.parent)}, timeout=15, check=True)
    if "not found" in dependency.stdout:
        run("apt-get", "-o", "Acquire::Retries=2", "update", "-qq", timeout=180)
        run("apt-get", "install", "-q", "-y", "--no-install-recommends", "libgomp1", timeout=150)
    tests = subprocess.run([str(binary), "--version"], text=True, capture_output=True, check=True,
                           env={**os.environ, "LD_LIBRARY_PATH": str(binary.parent)}, timeout=20)
    if VERSION[1:] not in tests.stderr + tests.stdout:
        raise ValueError("The installed llama.cpp binary reports an unexpected version.")
    return binary.parent


def key(path, supplied=None):
    if path.exists():
        return
    value = supplied or secrets.token_urlsafe(32)
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,72}", value):
        raise ValueError("Invalid dashboard access key.")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(value + "\n")


def install(archive, key_file, *, compact_guest=False):
    guard(compact_guest)
    supplied = key_file.read_text().strip() if key_file else None
    with tempfile.TemporaryDirectory(prefix="robot-model-engine-") as location:
        work = Path(location)
        binaries = engine(obtain(archive, work), work)
        APP.mkdir(exist_ok=True)
        engine_version = APP / f"engine-{VERSION}-{ARCHIVE_SHA256[:12]}"
        if not engine_version.exists():
            staged = APP / f".engine-{secrets.token_hex(8)}"
            shutil.copytree(binaries, staged, symlinks=True)
            staged.rename(engine_version)
        pointer = APP / "engine"
        if pointer.is_dir() and not pointer.is_symlink():
            pointer.rename(APP / f"engine-previous-{secrets.token_hex(6)}")
        replacement = APP / f".engine-link-{secrets.token_hex(8)}"
        replacement.symlink_to(engine_version.name, target_is_directory=True)
        replacement.replace(pointer)
    for name in FILES:
        shutil.copyfile(SOURCE / name, APP / name)
    try:
        user = pwd.getpwnam(USER)
    except KeyError:
        run("useradd", "--system", "--user-group", "--no-create-home", "--home-dir", str(DATA),
            "--shell", "/usr/sbin/nologin", USER)
        user = pwd.getpwnam(USER)
    group = grp.getgrnam(USER)
    DATA.mkdir(mode=0o700, exist_ok=True)
    os.chown(DATA, user.pw_uid, group.gr_gid)
    for name, value in (("admin.key", supplied), ("client.key", None), ("engine.key", None)):
        path = DATA / name
        key(path, value)
        os.chmod(path, 0o600)
        os.chown(path, user.pw_uid, group.gr_gid)
    # The unprivileged dashboard can manage this one fixed engine unit.
    sudoer = Path("/etc/sudoers.d/robot-model-server")
    sudoer.write_text("robot-model ALL=(root) NOPASSWD: /usr/bin/systemctl start robot-model-engine.service, "
                      "/usr/bin/systemctl stop robot-model-engine.service\n")
    sudoer.chmod(0o440)
    run("visudo", "-c", "-f", str(sudoer))
    # sudo's run directory must exist before systemd resolves ReadWritePaths.
    Path("/run/sudo").mkdir(mode=0o711, exist_ok=True)
    (SYSTEMD / DASHBOARD).write_text(DASHBOARD_UNIT)
    (SYSTEMD / ENGINE).write_text(ENGINE_UNIT)
    run("systemctl", "daemon-reload")
    run("systemctl", "enable", "--now", DASHBOARD)
    print(f"Model Server installed with llama.cpp CPU {VERSION}", flush=True)
    print("Dashboard on guest loopback port 8788", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-archive", type=Path)
    parser.add_argument("--admin-key-file", type=Path)
    parser.add_argument("--compact-guest", action="store_true", help="Allow a 16 GiB VM sized for a small model")
    args = parser.parse_args()
    try:
        install(args.engine_archive, args.admin_key_file, compact_guest=args.compact_guest)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
