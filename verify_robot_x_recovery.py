"""Exercise the Robot X console restart policy inside a disposable VM."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import mkdtemp

from boot_kernel import ROOT, boot, build, seed_state, source_identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="kvm")
    args = parser.parse_args()
    runs = ROOT / ".runs"
    runs.mkdir(exist_ok=True)
    run = Path(mkdtemp(prefix="robot-x-user-recovery-", dir=runs))
    production_id, _ = source_identity()
    fixture_id = hashlib.sha256(f"{production_id}/console-recovery-fixture".encode()).hexdigest()[:16]
    _, disk = build(run, fixture_id, user_fault_fixture=True)
    state = run / "state.img"
    seed_state(state, ROOT / "BOOT_CHECKLIST.md")
    _, _, evidence = boot(run, disk, state, fixture_id, False, accel=args.accel, verify_user_fault=True)
    receipt = {"production_build_id": production_id, "fixture_build_id": fixture_id,
               "accelerator": args.accel, **evidence}
    (run / "result.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt))
    print(f"Run artifacts: {run}")


if __name__ == "__main__":
    main()
