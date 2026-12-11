"""Studio host diagnostics and operation-specific prerequisites."""

from functools import lru_cache
from importlib.util import find_spec
import os
from pathlib import Path
import platform
import re
import shutil

from install import VMWARE_IMAGE
from model_server_vm import profile_dir, RUNS, PROFILE as MODEL_SERVER_PROFILE
import json
from vm_smoke import FIRMWARE, IMAGE, ROOT, checked_image

UBUNTU_IMAGES = {
    "qemu": (ROOT / ".images" / IMAGE, "https://cloud-images.ubuntu.com/minimal/releases/noble/release/"),
    "vmware": (ROOT / ".images" / "vmware" / VMWARE_IMAGE, "https://cloud-images.ubuntu.com/noble/current/"),
}
ROBOT_BUILD = ("gcc", "ld", "objcopy", "qemu-img")
QEMU_RUN = ("qemu-system-x86_64", "nice")


def diagnostics():
    available = None
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        match = re.search(r"^MemAvailable:\s+(\d+)", meminfo.read_text(), re.M)
        if match:
            available = int(match[1]) * 1024
    images = ROOT / ".images"
    return {
        "platform": f"{platform.system()} {platform.machine()}",
        "supported": platform.system() == "Linux" and platform.machine() == "x86_64",
        "tools": {name: bool(shutil.which(name)) for name in (
            "gcc", "ld", "objcopy", "qemu-system-x86_64",
            "qemu-img", "xorriso", "nice", "uv", "ssh", "ssh-keygen", "ssh-keyscan",
        )},
        "firmware": all((FIRMWARE / name).is_file() for name in ("OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd")),
        "kvm": os.access("/dev/kvm", os.R_OK | os.W_OK),
        "available_bytes": available,
        "free_disk_bytes": shutil.disk_usage(ROOT).free,
        "cpus": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
        "qemu_image": (images / IMAGE).is_file() and (images / "SHA256SUMS").is_file(),
        "vmware_image": (images / "vmware" / VMWARE_IMAGE).is_file()
        and (images / "vmware" / "SHA256SUMS").is_file(),
    }


def integer(data, key, low, high):
    value = data.get(key)
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key}: {low}–{high}")
    return str(value)


def input_file(data, key, suffix):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > 4096:
        raise ValueError(f"{key}: invalid local path")
    if not value.strip():
        return None
    path = Path(value.strip()).expanduser()
    path = (ROOT / path).resolve()
    if path.suffix.lower() != suffix or not path.is_file():
        raise ValueError(f"{key}: choose an existing {suffix} file")
    return str(path)


def image_integrity(path):
    try:
        checked_image(path)
    except (OSError, ValueError):
        return False
    return True


@lru_cache(maxsize=12)
def cached_image_integrity(path, signature):
    return image_integrity(path)


def preflight(data, host=None, recheck=False):
    host = host or diagnostics()
    problems = []

    def add(code, message):
        problems.append({"code": code, "message": message})

    kind = data.get("kind")
    if kind not in ("robot-install", "robot-iso", "robot-import", "robot-workspace",
                    "robot-grow", "robot-checklist", "training", "model-server", "simulation", "ubuntu"):
        raise ValueError("Unknown Studio operation")
    if not host["supported"]:
        add("platform", "Эта версия Studio проверена на Linux x86-64.")
    if host["free_disk_bytes"] <= 0:
        add("disk", "На диске проекта закончилось свободное место.")
    training_run = kind == "training" and data.get("run") is True
    model_server = kind == "model-server"
    resume = data.get("resume", "") if model_server else ""
    live_vm = kind in ("robot-workspace", "simulation") or training_run or model_server
    required = set(QEMU_RUN if live_vm else ())
    if kind in ("robot-install", "robot-iso") or (kind == "robot-workspace" and not data.get("prepared")):
        required.update(ROBOT_BUILD)
    if kind in ("robot-iso", "robot-import", "training", "simulation"):
        required.add("xorriso")
    if kind in ("training", "simulation"):
        required.add("qemu-img")
    if model_server:
        required.update(("ssh", "ssh-keygen", "ssh-keyscan"))
        if not resume:
            required.update(("qemu-img", "xorriso"))
    if kind == "simulation" and data.get("integrated") is True:
        required.update(ROBOT_BUILD)
        if find_spec("mcp") is None:
            required.add("uv")
    missing = sorted(name for name in required if not host["tools"].get(name))
    if missing:
        add("tools", "Установите необходимые команды: " + ", ".join(missing) + ".")
    if live_vm:
        if not model_server and not host["firmware"]:
            add("firmware", "Не найдена прошивка OVMF для запуска UEFI-гостя.")
        if not host["kvm"]:
            add("kvm", "Нет доступа к /dev/kvm. Проверьте виртуализацию и права пользователя.")
        ram = 256 * 1024**2 if kind == "robot-workspace" else 1024**3
        if model_server:
            try:
                if resume:
                    if not isinstance(resume, str) or not MODEL_SERVER_PROFILE.fullmatch(resume):
                        raise ValueError("Unknown saved profile.")
                    saved = json.loads((profile_dir(RUNS / resume) / "profile.json").read_text())
                    ram_gib, cpus = saved["ram_gib"], saved["vcpus"]
                else:
                    ram_gib = int(integer(data, "ram", 32, 1024))
                    cpus = int(integer(data, "cpus", 1, 256))
                    integer(data, "disk", 8, 4096)
                ram = (ram_gib + 8) * 1024**3
                if host["cpus"] is not None and cpus > host["cpus"]:
                    add("cpu", "Запрошено больше vCPU, чем доступно Studio.")
            except (ValueError, OSError, KeyError, TypeError):
                add("configuration", "Проверьте RAM, vCPU, диск или сохранённый профиль сервера моделей.")
        if training_run:
            try:
                ram = (int(integer(data, "ram", 2, 1024)) + 2) * 1024**3
                cpus = int(integer(data, "cpus", 1, 256))
                if host["cpus"] is not None and cpus > host["cpus"]:
                    add("cpu", "Запрошено больше vCPU, чем доступно Studio.")
            except ValueError:
                add("configuration", "Проверьте значения RAM и vCPU.")
        if host["available_bytes"] is None or host["available_bytes"] < ram:
            add("ram", "Не подтверждён объём свободной RAM для выбранного запуска.")
    if kind in ("training", "simulation") or (model_server and not resume):
        hypervisor = "qemu" if model_server else data.get("hypervisor", "qemu")
        if not isinstance(hypervisor, str) or hypervisor not in UBUNTU_IMAGES:
            add("hypervisor", "Выберите QEMU или VMware.")
        else:
            try:
                override = input_file(data, "image", ".img") if kind in ("training", "model-server") else None
                image = Path(override) if override else UBUNTU_IMAGES[hypervisor][0]
                sums = image.with_name("SHA256SUMS")
                if not image.is_file():
                    add("image", "Укажите образ Ubuntu или нажмите «Получить и проверить Ubuntu».")
                elif not sums.is_file():
                    add("image_manifest", "Положите SHA256SUMS из того же выпуска рядом с образом Ubuntu.")
                else:
                    signature = tuple((info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)
                                      for info in (image.stat(), sums.stat()))
                    verified = image_integrity(image) if recheck else cached_image_integrity(image, signature)
                    if not verified:
                        add("image_checksum", "SHA-256 образа Ubuntu расходится с SHA256SUMS.")
            except (OSError, ValueError):
                add("image", "Не удалось прочитать указанный файл образа Ubuntu.")
    if training_run:
        try:
            if data.get("hypervisor") != "qemu" or not input_file(data, "payload", ".iso"):
                add("payload", "Для обучения выберите QEMU и подготовленный ISO LoRA.")
        except ValueError:
            add("payload", "Не найден указанный ISO LoRA.")
    if kind == "robot-import":
        try:
            if not input_file(data, "image", ".iso"):
                add("iso", "Укажите путь к ISO Robot X.")
        except ValueError:
            add("iso", "Указанный ISO Robot X не найден.")
    return {"ready": not problems, "problems": problems}


class PreflightBlocked(ValueError):
    def __init__(self, report):
        self.report = report
