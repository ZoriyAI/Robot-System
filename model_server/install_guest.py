"""Install Model Server into a dedicated Ubuntu 24.04 VM."""

from pathlib import Path
from urllib.request import urlopen
import argparse
import grp
import hashlib
import json
import os
import platform
import pwd
import re
import secrets
import shutil
import subprocess
import tarfile
import tempfile

if __package__:
    from .acceleration import nvidia_devices
else:
    from acceleration import nvidia_devices

SOURCE = Path(__file__).resolve().parent
APP = Path("/opt/robot-model-server")
DATA = Path("/var/lib/robot-model-server")
USER = "robot-model"
VERSION = "b13171"
ARCHIVE_SHA256 = "9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b"
DOWNLOAD = f"https://github.com/ggml-org/llama.cpp/releases/download/{VERSION}/llama-{VERSION}-bin-ubuntu-x64.tar.gz"
CUDA_DOWNLOAD = DOWNLOAD.replace("-bin-ubuntu-x64", "-bin-ubuntu-cuda-12.8-x64")
CUDA_LIBRARIES = CUDA_DOWNLOAD.replace(f"/llama-{VERSION}", f"/cudart-llama-{VERSION}")
CUDA_SHA256 = "cf3216ad10c759152cefae78fd99ed06c3463a0fbe0ca90d03acf237cf666742"
CUDA_LIBRARIES_SHA256 = "ae71fc04fd352174d58f64280ffec8fef0b082e78abab54cf32b711581878699"
FILES = ("runtime.py", "bench.py", "common.py", "engine.py", "library.py", "hub_import.py", "capacity.py", "traffic.py",
         "catalog.json", "dashboard.html", "dashboard.css", "dashboard.js", "history.py", "acceleration.py")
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


def obtain(override, work, download=DOWNLOAD, checksum=ARCHIVE_SHA256, maximum=64 * 1024**2):
    if override:
        path = override.resolve()
    else:
        path = work / download.rsplit("/", 1)[1]
        print(f"Downloading {path.name}", flush=True)
        with urlopen(download, timeout=50) as source, path.open("xb") as output:
            size = 0
            while chunk := source.read(1024 * 1024):
                size += len(chunk)
                if size > maximum:
                    raise ValueError("Unexpected llama.cpp archive size.")
                output.write(chunk)
    with path.open("rb") as source:
        actual = hashlib.file_digest(source, "sha256").hexdigest()
    if actual != checksum:
        raise ValueError("The llama.cpp archive does not match the pinned SHA-256.")
    return path


def engine(archive, work, cuda_libraries=None):
    unpacked = work / ("unpacked-cuda" if cuda_libraries else "unpacked-cpu")
    unpacked.mkdir()
    with tarfile.open(archive) as source:
        source.extractall(unpacked, filter="data")
    binary = next(unpacked.rglob("llama-server"), None)
    if not binary or not (binary.parent / "llama-bench").is_file():
        raise ValueError("Expected llama-server and llama-bench in the CPU archive.")
    if cuda_libraries:
        libraries = work / "cuda-libraries"
        libraries.mkdir()
        with tarfile.open(cuda_libraries) as source:
            source.extractall(libraries, filter="data")
        installed = list(libraries.rglob("*.so*"))
        if not any(entry.name.startswith("libcudart.so") for entry in installed):
            raise ValueError("The verified runtime archive does not contain CUDA libraries.")
        for entry in installed:
            if entry.is_file():
                shutil.copyfile(entry, binary.parent / entry.name)
    dependency = subprocess.run(["ldd", str(binary)], text=True, capture_output=True,
                                env={**os.environ, "LD_LIBRARY_PATH": str(binary.parent)}, timeout=15, check=True)
    if "not found" in dependency.stdout:
        run("apt-get", "-o", "Acquire::Retries=2", "update", "-qq", timeout=180)
        run("apt-get", "install", "-q", "-y", "--no-install-recommends", "libgomp1", timeout=150)
    tests = subprocess.run([str(binary), "--version"], text=True, capture_output=True, check=True,
                           env={**os.environ, "LD_LIBRARY_PATH": str(binary.parent)}, timeout=20)
    if VERSION[1:] not in tests.stderr + tests.stdout:
        raise ValueError("The installed llama.cpp binary reports an unexpected version.")
    if cuda_libraries:
        shown = subprocess.run([str(binary), "--list-devices"], text=True, capture_output=True, check=True,
                               env={**os.environ, "LD_LIBRARY_PATH": str(binary.parent)}, timeout=30)
        if not re.search(r"(?m)^\s*CUDA\d+:", shown.stdout + shown.stderr):
            raise ValueError("The verified CUDA build did not report an available NVIDIA device.")
    return binary.parent


def choose_engine(archive, work, compute):
    devices = nvidia_devices() if compute != "cpu" and archive is None else []
    if devices:
        try:
            binary = obtain(None, work, CUDA_DOWNLOAD, CUDA_SHA256, 231041958)
            libraries = obtain(None, work, CUDA_LIBRARIES, CUDA_LIBRARIES_SHA256, 594373580)
            return engine(binary, work, libraries), {"requested": compute, "runtime": "cuda"}, CUDA_SHA256
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            if compute == "gpu":
                raise
            print(f"CUDA verification did not complete. Installing the CPU runtime. {error}", flush=True)
    elif compute == "gpu":
        raise ValueError("An NVIDIA device must be visible inside the guest for GPU installation.")
    return engine(obtain(archive, work), work), {"requested": compute, "runtime": "cpu"}, ARCHIVE_SHA256


def key(path, supplied=None):
    if path.exists():
        return
    value = supplied or secrets.token_urlsafe(32)
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,72}", value):
        raise ValueError("Invalid dashboard access key.")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as output:
        output.write(value + "\n")


def install(archive, key_file, *, compact_guest=False, compute="auto"):
    guard(compact_guest)
    supplied = key_file.read_text().strip() if key_file else None
    with tempfile.TemporaryDirectory(prefix="robot-model-engine-") as location:
        work = Path(location)
        binaries, capabilities, engine_hash = choose_engine(archive, work, compute)
        APP.mkdir(exist_ok=True)
        engine_version = APP / f"engine-{VERSION}-{engine_hash[:12]}"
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
        (APP / "compute.json").write_text(json.dumps(capabilities) + "\n")
    for name in FILES:
        shutil.copyfile(SOURCE / name, APP / name)
    shutil.copyfile(SOURCE / "bot_node.py", APP / "bot_node.py")
    shutil.copytree(SOURCE, APP / "bot-package" / "model_server", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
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
    print(f"Model Server installed with llama.cpp {VERSION} ({capabilities['runtime']})", flush=True)
    print("Dashboard on guest loopback port 8788", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-archive", type=Path)
    parser.add_argument("--admin-key-file", type=Path)
    parser.add_argument("--compact-guest", action="store_true", help="Allow a 16 GiB VM sized for a small model")
    parser.add_argument("--compute", choices=("auto", "cpu", "gpu"), default="auto",
                        help="Detect the guest accelerator or require a specific backend")
    args = parser.parse_args()
    try:
        install(args.engine_archive, args.admin_key_file, compact_guest=args.compact_guest, compute=args.compute)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
