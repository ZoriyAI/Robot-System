"""Studio host diagnostics and operation-specific prerequisites."""

import errno
import fcntl
from functools import lru_cache
from importlib.util import find_spec
import json
import os
from pathlib import Path
import platform
import re
import shutil

from install import VMWARE_IMAGE, checkpoint_payload, saved_training
from model_server_vm import profile_dir, RUNS, PROFILE as MODEL_SERVER_PROFILE
from training.prepare_lora import MODEL_FILES
from training.sft_corpus import CorpusError, DEFAULT_SEED, MAX_SEED, MAX_SPLIT_BYTES, read_splits
from ubuntu_image import UbuntuImageError, available_image, checked_image, metadata
from vm_smoke import FIRMWARE, IMAGE, ROOT

UBUNTU_IMAGES = {
    "qemu": (ROOT / ".images" / IMAGE, "https://cloud-images.ubuntu.com/minimal/releases/noble/release/"),
    "vmware": (ROOT / ".images" / "vmware" / VMWARE_IMAGE, "https://cloud-images.ubuntu.com/noble/current/"),
}
ROBOT_BUILD = ("gcc", "ld", "objcopy", "qemu-img")
QEMU_RUN = ("qemu-system-x86_64", "nice")
KVM_DEVICE = Path("/dev/kvm")
KVM_GET_API_VERSION = 0xAE00
KVM_API_VERSION = 12
KVM_MESSAGES = {
    "missing": ("Ускорение KVM недоступно: устройства /dev/kvm нет. Проверьте виртуализацию в UEFI или поддержку вложенной виртуализации у провайдера.",
                "KVM acceleration is unavailable: /dev/kvm is missing. Check virtualization in UEFI or ask your VM provider about nested virtualization."),
    "permission_denied": ("Устройство /dev/kvm найдено, но текущий сеанс не может его открыть. Проверьте права с помощью ls -l /dev/kvm и id. После выдачи доступа войдите заново и повторите проверку.",
                          "/dev/kvm exists but this session cannot open it. Check access with ls -l /dev/kvm and id. Sign in again after access is granted, then recheck."),
    "unavailable": ("Studio не получила ответ от KVM. Проверьте драйвер виртуализации на хосте или обратитесь к провайдеру VM.",
                    "Studio could not query KVM. Check the host virtualization driver or ask your VM provider."),
}


def inspect_kvm(device=KVM_DEVICE):
    """Query the documented Linux x86 KVM API without starting a guest."""
    try:
        fd = os.open(device, os.O_RDWR | os.O_CLOEXEC | os.O_NONBLOCK)
    except FileNotFoundError:
        return "missing"
    except PermissionError:
        return "permission_denied"
    except OSError:
        return "unavailable"
    try:
        version = fcntl.ioctl(fd, KVM_GET_API_VERSION)
    except OSError as error:
        return "permission_denied" if error.errno in (errno.EACCES, errno.EPERM) else "unavailable"
    finally:
        os.close(fd)
    return "available" if version == KVM_API_VERSION else "unavailable"


def diagnostics():
    available = None
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        match = re.search(r"^MemAvailable:\s+(\d+)", meminfo.read_text(), re.M)
        if match:
            available = int(match[1]) * 1024
    images = {name: available_image(path, RUNS) for name, (path, _) in UBUNTU_IMAGES.items()}
    supported = platform.system() == "Linux" and platform.machine() == "x86_64"
    kvm = inspect_kvm() if supported else "unsupported"
    return {
        "platform": f"{platform.system()} {platform.machine()}",
        "supported": supported,
        "tools": {name: bool(shutil.which(name)) for name in (
            "gcc", "ld", "objcopy", "qemu-system-x86_64",
            "qemu-img", "xorriso", "nice", "uv", "ssh", "ssh-keygen", "ssh-keyscan", "gpgv",
        )},
        "firmware": all((FIRMWARE / name).is_file() for name in ("OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd")),
        "kvm": kvm == "available",
        "kvm_status": kvm,
        "available_bytes": available,
        "free_disk_bytes": shutil.disk_usage(ROOT).free,
        "cpus": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count(),
        "qemu_image": all(path.is_file() for path in (images["qemu"], *metadata(images["qemu"]))),
        "vmware_image": all(path.is_file() for path in (images["vmware"], *metadata(images["vmware"]))),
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


def training_package_options(data):
    options = {}
    for key in ("packages", "model_dir"):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 4096:
            raise ValueError(f"{key}: choose a local directory.")
        path = (ROOT / Path(value.strip()).expanduser()).resolve()
        if not path.is_dir():
            raise ValueError(f"{key}: choose an existing directory.")
        options[key] = str(path)
    if not all((Path(options["model_dir"]) / name).is_file() for name in MODEL_FILES):
        raise ValueError("model_dir: choose a complete local Qwen2 snapshot.")
    revision = data.get("revision")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("revision: enter the exact 40-character model revision.")
    options["revision"] = revision
    for key in ("train_jsonl", "eval_jsonl"):
        value = input_file(data, key, ".jsonl")
        if not value or Path(value).stat().st_size > MAX_SPLIT_BYTES:
            raise ValueError(f"{key}: choose a JSONL file of at most 16 MiB.")
        options[key] = value
    options["max_sequence_length"] = integer(data, "max_sequence_length", 32, 512)
    options["sft_epochs"] = integer(data, "sft_epochs", 1, 10)
    options["seed"] = integer({"seed": data.get("seed", DEFAULT_SEED)}, "seed", 0, MAX_SEED)
    return options


def image_integrity(path):
    try:
        checked_image(path)
    except UbuntuImageError as error:
        return error.code
    except (OSError, ValueError):
        return "image"
    return None


@lru_cache(maxsize=12)
def cached_image_integrity(path, signature):
    return image_integrity(path)


def simulation_accelerator(data):
    accelerator = data.get("accelerator", "kvm")
    if accelerator not in ("kvm", "tcg"):
        raise ValueError("Choose KVM acceleration or TCG emulation.")
    return accelerator


def preflight(data, host=None, recheck=False):
    host = host or diagnostics()
    problems = []

    def add(code, message_ru, message_en):
        problems.append({"code": code, "message": message_ru, "message_ru": message_ru, "message_en": message_en})

    kind = data.get("kind")
    if kind not in ("robot-install", "robot-iso", "robot-import", "robot-workspace",
                    "robot-grow", "robot-checklist", "training", "training-resume", "training-package",
                    "model-server", "simulation", "ubuntu"):
        raise ValueError("Unknown Studio operation")
    if not host["supported"]:
        add("platform", "Эта версия Studio проверена на Linux x86-64.",
            "This version of Studio is verified on Linux x86-64.")
    if host["free_disk_bytes"] <= 0:
        add("disk", "На диске проекта закончилось свободное место.",
            "The project disk is out of free space.")
    resume_training = kind == "training-resume"
    training_run = resume_training or kind == "training" and data.get("run") is True
    model_server = kind == "model-server"
    resume = data.get("resume", "") if model_server else ""
    live_vm = kind in ("robot-workspace", "simulation") or training_run or model_server
    accelerator = simulation_accelerator(data) if kind == "simulation" else "kvm"
    required = set(QEMU_RUN if live_vm else ())
    if kind in ("robot-install", "robot-iso") or (kind == "robot-workspace" and not data.get("prepared")):
        required.update(ROBOT_BUILD)
    if kind in ("robot-iso", "robot-import", "training", "training-package", "simulation"):
        required.add("xorriso")
    if kind in ("training", "simulation"):
        required.add("qemu-img")
    if kind in ("ubuntu", "training", "simulation") or model_server and not resume:
        required.add("gpgv")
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
        names = ", ".join(missing)
        add("tools", f"Установите необходимые команды: {names}.", f"Install the required commands: {names}.")
    if live_vm:
        if not model_server and not host["firmware"]:
            add("firmware", "Не найдена прошивка OVMF для запуска UEFI-гостя.",
                "The OVMF firmware for the UEFI guest was not found.")
        if accelerator == "kvm" and host["supported"] and not host["kvm"]:
            status = host.get("kvm_status", "unavailable")
            add("kvm", *KVM_MESSAGES.get(status, KVM_MESSAGES["unavailable"]))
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
                    add("cpu", "Запрошено больше vCPU, чем доступно Studio.",
                        "The requested vCPU count exceeds what Studio can use.")
            except (ValueError, OSError, KeyError, TypeError):
                add("configuration", "Проверьте RAM, vCPU, диск или сохранённый профиль сервера моделей.",
                    "Check RAM, vCPUs, disk size, or the saved Model Server profile.")
        if training_run:
            try:
                if resume_training:
                    _, saved = saved_training(data.get("resume"))
                    ram_gib, cpus = saved["ram_gib"], saved["vcpus"]
                else:
                    ram_gib = int(integer(data, "ram", 2, 1024))
                    cpus = int(integer(data, "cpus", 1, 256))
                ram = (ram_gib + 2) * 1024**3
                if host["cpus"] is not None and cpus > host["cpus"]:
                    add("cpu", "Запрошено больше vCPU, чем доступно Studio.",
                        "The requested vCPU count exceeds what Studio can use.")
            except (ValueError, OSError, TypeError, KeyError):
                add("configuration", "Проверьте значения RAM и vCPU.",
                    "Check RAM and vCPU values.")
        if host["available_bytes"] is None or host["available_bytes"] < ram:
            add("ram", "Не подтверждён объём свободной RAM для выбранного запуска.",
                "The available RAM could not be confirmed for this launch.")
    if kind in ("training", "simulation") or (model_server and not resume):
        hypervisor = "qemu" if model_server else data.get("hypervisor", "qemu")
        if not isinstance(hypervisor, str) or hypervisor not in UBUNTU_IMAGES:
            add("hypervisor", "Выберите QEMU или VMware.",
                "Choose QEMU or VMware.")
        else:
            try:
                override = input_file(data, "image", ".img") if kind in ("training", "model-server") else None
                image = Path(override) if override else available_image(UBUNTU_IMAGES[hypervisor][0], RUNS)
                files = (image, *metadata(image))
                if not image.is_file():
                    add("image", "Укажите образ Ubuntu или нажмите «Получить и проверить Ubuntu».",
                        "Select an Ubuntu image or choose Download and verify Ubuntu.")
                elif not all(path.is_file() for path in files):
                    add("image_manifest", "Положите SHA256SUMS и SHA256SUMS.gpg из того же выпуска рядом с образом Ubuntu.",
                        "Place SHA256SUMS and SHA256SUMS.gpg from the same release next to the Ubuntu image.")
                elif "gpgv" not in missing:
                    stats = tuple((info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)
                                  for info in (path.stat() for path in files))
                    code = image_integrity(image) if recheck else cached_image_integrity(image, stats)
                    if code == "image_checksum":
                        add(code, "SHA-256 образа Ubuntu расходится с подписанным списком.",
                            "The Ubuntu image SHA-256 does not match the signed checksum list.")
                    elif code:
                        add(code, "Не удалось подтвердить подписанный образ Canonical. Получите все три файла из одного выпуска.",
                            "Canonical's signed image could not be verified. Get all three files from the same release.")
            except (OSError, ValueError):
                add("image", "Не удалось прочитать указанный файл образа Ubuntu.",
                    "Studio could not read the selected Ubuntu image.")
    if training_run and not resume_training:
        try:
            payload = input_file(data, "payload", ".iso")
            if data.get("hypervisor") != "qemu" or not payload:
                add("payload", "Для обучения выберите QEMU и подготовленный ISO LoRA.",
                    "Select QEMU and a prepared LoRA ISO for training.")
            elif data.get("checkpoint_every") and not checkpoint_payload(payload):
                add("checkpoint_payload", "Соберите ISO LoRA заново с помощью training/prepare_lora.py из этой версии.",
                    "Rebuild the LoRA ISO with training/prepare_lora.py from this release to use checkpoints.")
        except ValueError:
            add("payload", "Не найден указанный ISO LoRA.",
                "The selected LoRA ISO was not found.")
    if kind == "training-package":
        try:
            options = training_package_options(data)
        except (OSError, ValueError):
            add("training_inputs", "Проверьте папки CPU-пакетов и модели Qwen2, ревизию и оба файла JSONL.",
                "Check the CPU package and Qwen2 folders, the exact revision, and both JSONL files.")
        else:
            if recheck:
                try:
                    read_splits(Path(options["train_jsonl"]), Path(options["eval_jsonl"]))
                except CorpusError as error:
                    add("training_data", error.russian, str(error))
                except OSError:
                    add("training_data", "Не удалось прочитать оба файла JSONL.",
                        "Studio could not read both JSONL files.")
    if kind == "robot-import":
        try:
            if not input_file(data, "image", ".iso"):
                add("iso", "Укажите путь к ISO Robot X.",
                    "Enter the path to a Robot X ISO.")
        except ValueError:
            add("iso", "Указанный ISO Robot X не найден.",
                "The selected Robot X ISO was not found.")
    return {"ready": not problems, "problems": problems}


class PreflightBlocked(ValueError):
    def __init__(self, report):
        self.report = report
