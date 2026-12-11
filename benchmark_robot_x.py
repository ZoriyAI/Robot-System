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
import sys
import tempfile

from boot_kernel import GUEST_MEMORY_MIB, ROOT, boot, build, seed_state, sha256, source_identity
from qemu_firmware import require_firmware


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


def environment(run, accel):
    env = {"hypervisor": f"QEMU/{accel.upper()}", "guest_ram_mib": GUEST_MEMORY_MIB,
           "guest_vcpus": 1, "cpu_affinity": sorted(os.sched_getaffinity(0)),
           "disk_medium": subprocess.check_output(["stat", "-f", "-c", "%T", str(run)], text=True).strip(),
           "qemu_version": subprocess.check_output(["qemu-system-x86_64", "--version"], text=True).splitlines()[0],
           "ovmf_sha256": sha256(require_firmware().code), "harness_sha256": sha256(ROOT / "boot_kernel.py")}
    processor = re.search(r"^model name\s*:\s*(.+)$", Path("/proc/cpuinfo").read_text(), re.M)
    env["host_cpu"] = processor[1] if processor else None
    return env


def summarize(samples):
    summary = {}
    for stage in ("first_boot", "cold_reopen"):
        summary[stage] = {}
        for key in ("console_ready_ms", "journal_status_ms"):
            values = [sample[stage][key] for sample in samples]
            summary[stage][key] = {"median": median(values), "min": min(values), "max": max(values)}
    return summary


def disk_identity(build_id, disk, state):
    return {"build_id": build_id, "disk_sha256": sha256(disk), "initial_state_sha256": sha256(state)}


def run_series(run, accel, repeats):
    fixed = run / "fixed"
    fixed.mkdir()
    build_id, _ = source_identity()
    _, disk = build(fixed, build_id)
    base_state = fixed / "state.img"
    seed_state(base_state, ROOT / "BOOT_CHECKLIST.md")
    identity = disk_identity(build_id, disk, base_state)
    samples = [trial(run / f"trial-{n}", disk, base_state, identity, accel, n) for n in range(1, repeats + 1)]
    return {
        "schema": "robot-system/robot-x-response/v1",
        "observed_at": datetime.now(timezone.utc).isoformat(), "environment": {**identity, **environment(run, accel)},
        "methods": {
            "console_ready_ms": "Host clock from starting QEMU to receiving the verified ring-3 console prompt.",
            "journal_status_ms": "Host elapsed time for one status command and validated journal checklist reply.",
        },
        "samples": samples, "summary": summarize(samples),
    }


def run_paired(run, baseline, accel, repeats):
    folder = run / "fixed"
    folder.mkdir()
    candidate_id, _ = source_identity()
    _, candidate_disk = build(folder, candidate_id)
    result = subprocess.run([sys.executable, "-B", "boot_kernel.py", "--image-only"], cwd=baseline,
                            check=True, capture_output=True, text=True)
    old_disk = next((Path(line.removeprefix("x86-64 UEFI boot disk: ")) for line in result.stdout.splitlines()
                     if line.startswith("x86-64 UEFI boot disk: ")), None)
    if old_disk is None or not old_disk.is_file():
        raise ValueError("Baseline did not produce a Robot X boot disk.")
    old_id = subprocess.check_output([sys.executable, "-B", "-c",
                                      "from boot_kernel import source_identity; print(source_identity()[0])"],
                                     cwd=baseline, text=True).strip()
    versions = {"before": (old_id, old_disk), "after": (candidate_id, candidate_disk)}
    populated = run / "populated.md"
    populated.write_text("".join(f"- [ ] Read sensor status for test channel {n}\n" for n in range(1, 97)))
    samples, summary = {}, {}
    for profile, instructions in (("standard", ROOT / "BOOT_CHECKLIST.md"), ("populated", populated)):
        state = folder / f"{profile}.img"
        seed_state(state, instructions)
        observations = {name: [] for name in versions}
        for n in range(1, repeats + 1):
            order = list(versions) if n % 2 else list(reversed(versions))
            for name in order:
                build_id, disk = versions[name]
                identity = disk_identity(build_id, disk, state)
                observations[name].append(trial(run / f"{profile}-{name}-{n}", disk, state, identity, accel, n))
        samples[profile] = observations
        summary[profile] = {name: summarize(rows) for name, rows in observations.items()}
    return {"schema": "robot-system/robot-x-paired-response/v1", "observed_at": datetime.now(timezone.utc).isoformat(),
            "environment": {**environment(run, accel), "populated_start_tasks": 96},
            "versions": {name: {"build_id": build_id, "disk_sha256": sha256(disk)}
                         for name, (build_id, disk) in versions.items()}, "samples": samples, "summary": summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="kvm")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--baseline", type=Path, help="Trusted Robot X checkout for interleaved before/after runs")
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
        report = (run_paired(run, args.baseline.resolve(), args.accel, args.repetitions) if args.baseline
                  else run_series(run, args.accel, args.repetitions))
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(report, target, indent=2, allow_nan=False)
            target.write("\n")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
