"""Select an inference backend from a verified guest build and current free memory."""

from dataclasses import dataclass
import re
import shutil
import subprocess


@dataclass(frozen=True)
class NVIDIADevice:
    uuid: str
    name: str
    free_mib: int


def parse_devices(text):
    devices = []
    for line in text.splitlines():
        fields = line.split(",", maxsplit=2)
        if len(fields) != 3:
            continue
        ident, name, free = (field.strip() for field in fields)
        if re.fullmatch(r"GPU-[a-fA-F0-9-]+", ident) and name and free.isascii() and free.isdecimal():
            devices.append(NVIDIADevice(ident, name, int(free)))
    return devices


def nvidia_devices():
    utility = shutil.which("nvidia-smi")
    if utility is None:
        return []
    try:
        proc = subprocess.run([utility, "--query-gpu=uuid,name,memory.free", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=6, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return parse_devices(proc.stdout) if proc.returncode == 0 else []


def select_backend(requested, runtime, devices, required_bytes):
    if requested not in {"auto", "cpu", "gpu"}:
        raise ValueError("Choose Auto, CPU, or GPU.")
    if requested == "cpu":
        return {"selected": "cpu", "reason": "cpu_requested"}
    viable = [gpu for gpu in devices if gpu.free_mib * 1024**2 >= required_bytes]
    if runtime == "cuda" and viable:
        best = max(viable, key=lambda device: (device.free_mib, device.uuid))
        return {"selected": "cuda", "device": best.uuid, "reason": "cuda_and_memory_verified"}
    reason = "no_cuda_runtime" if runtime != "cuda" else ("no_nvidia_device" if not devices else "insufficient_vram")
    if requested == "gpu":
        raise ValueError("The requested GPU backend is unavailable: " + reason.replace("_", " ") + ".")
    return {"selected": "cpu", "reason": reason}
