"""Measure Ubuntu simulator readiness on alternating KVM and TCG boots."""

import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
import signal
from statistics import median
import subprocess
import sys

from vm_smoke import ROOT


RECEIPT_KEYS = (
    "ubuntu_image_sha256", "stage", "socket_seconds", "ready_seconds",
    "readiness_timeout_seconds", "failure", "serial_tail_markers",
)
OPTIONAL_RECEIPT_KEYS = ("outcome", "verification_phase")
ACCELERATORS = ("kvm", "tcg")


def receipt_from_output(stdout):
    prefix = "Run artifacts: "
    for line in stdout.splitlines():
        if line.startswith(prefix):
            receipt = (Path(line.removeprefix(prefix)) / "startup.json").resolve()
            if not receipt.is_relative_to((ROOT / ".runs").resolve()):
                return None
            try:
                raw = json.loads(receipt.read_text(encoding="utf-8"))
                return {**{key: raw[key] for key in RECEIPT_KEYS},
                        **{key: raw[key] for key in OPTIONAL_RECEIPT_KEYS if key in raw}}
            except (OSError, KeyError, ValueError, TypeError):
                return None
    return None


def collect(accel, pair):
    command = [sys.executable, "-B", "vm_smoke.py", "--accel", accel,
               "--check-validation", "docs/DEVICE-VALIDATION.json"]
    with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, start_new_session=True,
                          env={**os.environ, "ROBOT_STUDIO_JOB": "1"}) as guest:
        outcome = None
        try:
            stdout, _ = guest.communicate(timeout=330)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
            outcome = "timeout" if isinstance(error, subprocess.TimeoutExpired) else "cancelled"
            with suppress(ProcessLookupError):
                os.killpg(guest.pid, signal.SIGINT)
            try:
                stdout, _ = guest.communicate(timeout=12)
            except subprocess.TimeoutExpired:
                with suppress(ProcessLookupError):
                    os.killpg(guest.pid, signal.SIGKILL)
                stdout, _ = guest.communicate()
        reading = receipt_from_output(stdout)
    if outcome is None:
        outcome = "passed" if guest.returncode == 0 and reading else "failed"
    return {"pair": pair, "accelerator": accel, "outcome": outcome, "startup": reading}


def summarize(trials, accel):
    chosen = [trial for trial in trials if trial["accelerator"] == accel]
    records = [trial["startup"] for trial in chosen if trial["startup"] is not None]
    image_hashes = {reading["ubuntu_image_sha256"] for reading in records}
    summary = {"attempts": len(chosen), "api_checks_passed": sum(t["outcome"] == "passed" for t in chosen),
               "image_hashes": sorted(image_hashes)}
    for key in ("socket_seconds", "ready_seconds"):
        values = [r[key] for r in records if r[key] is not None]
        summary[key] = (
            {"samples": len(values), "median": median(values), "min": min(values), "max": max(values)}
            if values and len(image_hashes) == 1 else None
        )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=5, help="Pairs of fresh guest starts (1–20)")
    parser.add_argument("--output", type=Path, required=True, help="New JSON filename")
    args = parser.parse_args()
    if not 1 <= args.repetitions <= 20:
        parser.error("--repetitions must be between 1 and 20")
    samples = []
    # Reserve the output first. Persist completed attempts in case an operator ends the series.
    with args.output.open("x", encoding="utf-8") as stream:
        for pair in range(1, args.repetitions + 1):
            for accel in ACCELERATORS if pair % 2 else reversed(ACCELERATORS):
                slot = collect(accel, pair)
                samples.append(slot)
                print(f"{pair}/{args.repetitions} {accel}: {slot['outcome']}", flush=True)
                report = {"repetitions": args.repetitions, "guest_ram_mib": 1024, "guest_vcpus": 1,
                          "trials": samples, "summary": {a: summarize(samples, a) for a in ACCELERATORS}}
                stream.seek(0)
                json.dump(report, stream, indent=2)
                stream.write("\n")
                stream.truncate()
                stream.flush()
                if slot["outcome"] == "cancelled":
                    sys.exit(130)
    return 0 if all(t["outcome"] == "passed" for t in samples) else 1


if __name__ == "__main__":
    sys.exit(main())
