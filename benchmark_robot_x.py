"""Measure Robot X with one boot image and identical starting journal disks."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
from statistics import median
import subprocess
import tempfile

from boot_kernel import FIRMWARE, GUEST_MEMORY_MIB, ROOT, boot, build, seed_state, sha256, source_identity


def trial(folder, disk, base_state, identity, accel, ordinal):
    folder.mkdir()
    state = folder / "state.img"
    shutil.copyfile(base_state, state)
    if sha256(state) != identity["initial_state_sha256"]:
        raise RuntimeError("Initial journal disk does not match the series.")
    fresh, reopened = {}, {}
    load = os.getloadavg()
    _, _, console = boot(folder, disk, state, identity["build_id"], False, accel=accel, timings=fresh)
    saved = sha256(state)
    restart = folder / "reopen"
    restart.mkdir()
    _, _, recovery = boot(restart, disk, state, identity["build_id"], False, console, accel=accel, timings=reopened)
    if not all(recovery.values()) or sha256(state) != saved or sha256(disk) != identity["disk_sha256"]:
        raise RuntimeError("The disks or the recovered journal did not match the verified run.")
    return {"run": ordinal, **identity, "host_load_before": load, "first_boot": fresh,
            "cold_reopen": reopened, "journal_recovered": recovery}


def run_series(run, accel, repeats):
    fixed = run / "fixed"
    fixed.mkdir()
    build_id, _ = source_identity()
    _, disk = build(fixed, build_id)
    base_state = fixed / "state.img"
    seed_state(base_state, ROOT / "BOOT_CHECKLIST.md")
    identity = {"build_id": build_id, "disk_sha256": sha256(disk), "initial_state_sha256": sha256(base_state)}
    env = {**identity, "hypervisor": f"QEMU/{accel.upper()}", "guest_ram_mib": GUEST_MEMORY_MIB,
           "guest_vcpus": 1, "cpu_affinity": sorted(os.sched_getaffinity(0)),
           "disk_medium": subprocess.check_output(["stat", "-f", "-c", "%T", str(run)], text=True).strip(),
           "qemu_version": subprocess.check_output(["qemu-system-x86_64", "--version"], text=True).splitlines()[0],
           "ovmf_sha256": sha256(FIRMWARE / "OVMF_CODE_4M.fd"), "harness_sha256": sha256(ROOT / "boot_kernel.py")}
    processor = re.search(r"^model name\s*:\s*(.+)$", Path("/proc/cpuinfo").read_text(), re.M)
    env["host_cpu"] = processor[1] if processor else None
    samples = [trial(run / f"trial-{n}", disk, base_state, identity, accel, n) for n in range(1, repeats + 1)]
    summary = {}
    for stage in ("first_boot", "cold_reopen"):
        summary[stage] = {}
        for key in ("console_ready_ms", "journal_status_ms"):
            values = [sample[stage][key] for sample in samples]
            summary[stage][key] = {"median": median(values), "min": min(values), "max": max(values)}
    return {
        "schema": "robot-system/robot-x-response/v1",
        "observed_at": datetime.now(timezone.utc).isoformat(), "environment": env,
        "methods": {
            "console_ready_ms": "Host clock from starting QEMU to receiving the verified ring-3 console prompt.",
            "journal_status_ms": "Host elapsed time for one status command and validated journal checklist reply.",
        },
        "samples": samples, "summary": summary,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="kvm")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--workdir", type=Path, help="Parent folder for retained VM run artifacts")
    parser.add_argument("--output", type=Path, required=True, help="New JSON report")
    args = parser.parse_args()
    if not 1 <= args.repetitions <= 30:
        parser.error("Choose between 1 and 30 repetitions.")
    parent = args.workdir or ROOT / ".runs"
    parent.mkdir(parents=True, exist_ok=True)
    try:
        run = Path(tempfile.mkdtemp(dir=parent, prefix="robot-x-response-"))
        print(f"Run artifacts: {run}", flush=True)
        report = run_series(run, args.accel, args.repetitions)
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(report, target, indent=2, allow_nan=False)
            target.write("\n")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
