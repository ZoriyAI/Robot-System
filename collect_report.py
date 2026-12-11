"""Write a portable Robot-System verification receipt from local observations."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from urllib.request import ProxyHandler, Request, build_opener

from qemu_firmware import installed_firmware
from robot_agent import NoRedirect

ROOT = Path(__file__).resolve().parent
SCHEMA = "robot-system/verification-report/v1"
SHA256 = re.compile(r"[a-f0-9]{64}")
COMMIT = re.compile(r"[a-f0-9]{40}")
RELEASE = re.compile(r"v[0-9]+(?:\.[0-9]+){2}(?:[-.][a-zA-Z0-9.-]+)?")
SAFE_FILE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,159}")
MODEL_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,55}")
MEMORY_FIELDS = {"MemTotal", "MemAvailable", "SwapTotal"}
RENTED_STEPS = (
    "ssh_host_key_verified", "low_memory_refusal_verified", "drain_and_switch_verified",
    "open_code_answer_verified", "tunnel_reconnect_verified", "cold_boot_library_verified",
)
PROFILES = ("robot-x", "training-vm", "simulation", "model-server")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def json_object(path):
    if path.stat().st_size > 4 * 1024**2:
        raise ValueError("Supply a JSON receipt under 4 MiB.")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value


def command_output(*command, cwd=None):
    if shutil.which(command[0]) is None:
        return None
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=8, check=False)
    return result.stdout if result.returncode == 0 else None


def observed_version(command, pattern):
    try:
        if output := command_output(*command):
            match = re.search(pattern, output)
            return match[1] if match else None
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def system_observations():
    try:
        info = platform.freedesktop_os_release()
    except OSError:
        info = {}
    memory_file = Path("/proc/meminfo")
    memory_bytes = {}
    if memory_file.is_file():
        for line in memory_file.read_text().splitlines():
            key, _, value = line.partition(":")
            if key in MEMORY_FIELDS:
                memory_bytes[key] = 1024 * int(value.split()[0])
    boot = Path("/proc/sys/kernel/random/boot_id")
    tools = ("qemu-system-x86_64", "qemu-img", "xorriso", "ssh", "ssh-keygen", "vmware")
    return {
        "os": platform.system(), "distribution": info.get("ID"), "distribution_version": info.get("VERSION_ID"),
        "architecture": platform.machine(), "kernel": platform.release(), "logical_cpus": os.cpu_count(),
        "memory_bytes": {key: memory_bytes.get(key) for key in sorted(MEMORY_FIELDS)},
        "boot_identity_sha256": digest(boot) if boot.is_file() else None,
        "tools_available": {name: shutil.which(name) is not None for name in tools},
        "kvm_accessible": os.access("/dev/kvm", os.R_OK | os.W_OK),
        "qemu_version": observed_version(("qemu-system-x86_64", "--version"), r"QEMU emulator version ([0-9.]+)"),
        "vmware_version": observed_version(("vmware", "-v"), r"VMware Workstation ([0-9.]+)"),
        "ovmf_4m": installed_firmware() is not None,
    }


def archive_observations(artifact, sums):
    if not SAFE_FILE.fullmatch(artifact.name):
        raise ValueError("Use a published asset name.")
    if sums.stat().st_size > 256 * 1024:
        raise ValueError("Supply a release checksum manifest under 256 KiB.")
    expected = []
    for line in sums.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([a-f0-9]{64})\s+[* ]?(.+)", line)
        if match and match[2].removeprefix("./") == artifact.name:
            expected.append(match[1])
    if len(expected) != 1:
        raise ValueError("The release checksum manifest must list the asset once.")
    actual = digest(artifact)
    return {"name": artifact.name, "sha256": actual, "expected_sha256": expected[0], "matches": actual == expected[0]}


def runtime_observations(path, profile):
    data = json_object(path)
    evidence = {"receipt_sha256": digest(path), "passes": data.get("result") == "pass"}
    if profile == "robot-x":
        recovery = data.get("cold_boot_recovery", {})
        for key in ("startup_checklist", "session", "memory"):
            evidence[key + "_recovered"] = recovery.get(key) is True
        evidence["passes"] &= all(evidence[key + "_recovered"] for key in ("startup_checklist", "session", "memory"))
    elif profile == "training-vm":
        evidence["adapter_reloaded"] = data.get("adapter_reloaded") is True
        evidence["passes"] &= data.get("profile") == "training-vm" and evidence["adapter_reloaded"]
    elif profile == "simulation":
        api = data.get("api", {})
        evidence["device_api_verified"] = api.get("unauthorized_status") == 401 and api.get("stale_generation_status") == 409
        evidence["stop_latched"] = data.get("navigation", {}).get("stop_latched") is True
        task = data.get("task") or data.get("workflow", {}).get("task", {})
        evidence["task_succeeded"] = task.get("status") == "succeeded"
        evidence["passes"] = all(evidence[key] for key in ("device_api_verified", "stop_latched", "task_succeeded"))
    else:
        raise ValueError("Use the live Model Server observation for this profile.")
    return evidence


def model_observations(port, key_path, library):
    token = key_path.read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,72}", token):
        raise ValueError("The Model Server admin key file is invalid.")
    if not 1 <= port <= 65535:
        raise ValueError("Choose a valid Model Server loopback port.")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    req = Request(f"http://127.0.0.1:{port}/manage/status", headers={"X-Model-Token": token})
    with opener.open(req, timeout=15) as stream:
        raw = stream.read(2 * 1024**2 + 1)
    if len(raw) > 2 * 1024**2:
        raise ValueError("The Model Server status exceeded the supported size.")
    status = json.loads(raw)
    models = []
    for item in status["models"]:
        if not MODEL_ID.fullmatch(item["id"]):
            raise ValueError("Invalid installed model identity.")
        files = []
        for entry in item["files"]:
            name = entry["name"]
            expected = entry["sha256"]
            if not SAFE_FILE.fullmatch(name) or not SHA256.fullmatch(expected):
                raise ValueError("Invalid installed model file record.")
            check = None
            if library is not None:
                target = library / item["id"] / name
                check = target.is_file() and target.stat().st_size == entry["bytes"] and digest(target) == expected
            files.append({"bytes": entry["bytes"], "sha256": expected, "matches_disk": check})
        models.append({"id": item["id"], "files": files})
    active = status.get("active")
    memory = status.get("memory") or {}
    job = status.get("job") or {}
    return {
        "active_id": active["id"] if active else None, "switching": status.get("switching"),
        "memory_available_bytes": memory.get("MemAvailable"), "memory_total_bytes": memory.get("MemTotal"),
        "models": models, "last_operation": job.get("kind"), "last_operation_state": job.get("state"),
        "last_operation_code": job.get("code"),
    }


def report(args):
    commit = observed_version(("git", "-C", str(ROOT), "rev-parse", "HEAD"), r"^([a-f0-9]{40})$")
    checks = json_object(args.operator_checks) if args.operator_checks else {}
    if checks.keys() - set(RENTED_STEPS) or any(type(value) is not bool for value in checks.values()):
        raise ValueError("Operator checks must use the documented fields and boolean values.")
    data = {
        "schema": SCHEMA, "observed_at": datetime.now(timezone.utc).isoformat(),
        "profile": args.profile, "operator_declared_environment": args.environment,
        "source": {"release": args.release, "declared_commit": args.commit, "checkout_commit": commit,
                   "matches_declared_commit": commit == args.commit if commit and args.commit else None},
        "system": system_observations(),
        "archive": archive_observations(args.asset, args.checksums) if args.asset else None,
        "runtime_receipt": runtime_observations(args.result, args.profile) if args.result else None,
        "model_server": model_observations(args.model_port, args.admin_key, args.model_dir) if args.admin_key else None,
        "operator_checks": {field: checks.get(field) for field in RENTED_STEPS} if args.profile == "model-server" else None,
    }
    if args.compare:
        previous = json_object(args.compare)
        if previous.get("schema") != SCHEMA or previous.get("profile") != "model-server" or not previous.get("model_server"):
            raise ValueError("Compare with an earlier Model Server collector receipt.")
        old = previous["system"]["boot_identity_sha256"]
        new = data["system"]["boot_identity_sha256"]
        before = previous["model_server"]["models"]
        after = data["model_server"]["models"]

        def manifests(models):
            return {entry["id"]: [(file["bytes"], file["sha256"]) for file in entry["files"]] for entry in models}

        data["compared_to"] = {
            "report_sha256": digest(args.compare), "observed_boot_changed": old != new if old and new else None,
            "model_manifests_unchanged": bool(before and after) and manifests(before) == manifests(after),
            "all_model_files_rehashed": bool(after) and all(
                item["files"] and all(part["matches_disk"] is True for part in item["files"]) for item in after),
        }
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--environment", choices=("qemu-kvm", "qemu-tcg", "vmware-workstation", "rented-ubuntu"),
                        required=True, help="Description supplied by the operator")
    parser.add_argument("--release")
    parser.add_argument("--commit", help="Expected full release commit SHA")
    parser.add_argument("--asset", type=Path)
    parser.add_argument("--checksums", type=Path)
    parser.add_argument("--result", type=Path, help="A local first-run receipt for Robot X, training, or simulation")
    parser.add_argument("--admin-key", type=Path, help="Read Model Server status over its loopback port")
    parser.add_argument("--model-port", type=int, default=8788)
    parser.add_argument("--model-dir", type=Path, help="Also rehash installed model weights in this directory")
    parser.add_argument("--operator-checks", type=Path, help="Explicitly observed operator checks as JSON booleans")
    parser.add_argument("--compare", type=Path, help="Compare the current Model Server library with an earlier receipt")
    parser.add_argument("--output", type=Path, required=True, help="Create a new JSON file")
    args = parser.parse_args()
    if (args.release and not RELEASE.fullmatch(args.release)) or (args.commit and not COMMIT.fullmatch(args.commit)):
        parser.error("Provide a valid release tag and full lowercase commit SHA.")
    if bool(args.asset) != bool(args.checksums):
        parser.error("Provide --asset and --checksums together.")
    if (args.model_dir or args.compare) and not args.admin_key:
        parser.error("Reading models requires --admin-key.")
    if args.profile != "model-server" and (args.admin_key or args.operator_checks):
        parser.error("The Model Server options require --profile model-server.")
    try:
        data = report(args)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(data, output, ensure_ascii=False, indent=2, allow_nan=False)
            output.write("\n")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Could not collect the report: {error}\n")
    if data["archive"] and not data["archive"]["matches"]:
        return 1
    if data["runtime_receipt"] and not data["runtime_receipt"]["passes"]:
        return 1
    if args.model_dir and any(
        part["matches_disk"] is not True for item in data["model_server"]["models"] for part in item["files"]
    ):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
