"""Exercise a dedicated SATA journal disk on the Robot X QEMU-only build."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import mkdtemp

from boot_kernel import ROOT, boot, build, seed_state, sha256, source_identity


def check_refusal(folder, disk, state, build_id, accel, serial, reason):
    folder.mkdir()
    before = sha256(state)
    try:
        boot(folder, disk, state, build_id, False, accel=accel, sata_serial=serial)
    except RuntimeError:
        trace = (folder / "serial.log").read_text(errors="replace")
        if (f"ROBOT_AHCI_UNAVAILABLE {reason}" not in trace
                or "ROBOT_STATE_DISK_TRANSPORT ahci" in trace or sha256(state) != before):
            raise RuntimeError("Unexpected SATA rejection result")
    else:
        raise RuntimeError("An unrelated SATA disk was accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="kvm")
    args = parser.parse_args()
    root = ROOT / ".runs"
    root.mkdir(exist_ok=True)
    work = Path(mkdtemp(prefix="robot-x-ahci-", dir=root))
    source, _ = source_identity()
    driver = sha256(ROOT / "kernel/block_ahci.c")
    build_id = hashlib.sha256(f"{source}/{driver}/QEMU-AHCI".encode()).hexdigest()[:16]
    _, disk = build(work, build_id, qemu_ahci=True)
    state = work / "state.img"
    seed_state(state, ROOT / "BOOT_CHECKLIST.md")
    first = work / "first"
    first.mkdir()
    _, _, saved = boot(first, disk, state, build_id, False, accel=args.accel, sata_serial="ROBOTX_STATE")
    marker = "ROBOT_STATE_DISK_TRANSPORT ahci"
    if marker not in (first / "serial.log").read_text(errors="replace"):
        raise RuntimeError("The first boot did not select the SATA state disk.")
    recovery_dir = work / "recover"
    recovery_dir.mkdir()
    stored = sha256(state)
    _, _, recovered = boot(recovery_dir, disk, state, build_id, False, restored=saved, accel=args.accel,
                            sata_serial="ROBOTX_STATE")
    if marker not in (recovery_dir / "serial.log").read_text(errors="replace"):
        raise RuntimeError("The cold boot did not select the SATA state disk.")
    if not all(recovered.values()) or sha256(state) != stored:
        raise RuntimeError("The SATA journal did not read back after a cold boot.")
    check_refusal(work / "wrong-tag", disk, state, build_id, args.accel, "OTHER_DISK", "state-disk-tag")
    other_format = work / "other-format.img"
    with other_format.open("xb") as raw:
        raw.truncate(state.stat().st_size)
    check_refusal(work / "wrong-format", disk, other_format, build_id, args.accel,
                  "ROBOTX_STATE", "state-disk-format")
    receipt = {"source_build_id": source, "sata_test_build_id": build_id, "accelerator": args.accel,
               "journal_transport": "AHCI/SATA", "board": "QEMU q35",
               "cold_disk_recovery": recovered, "unchanged_on_reopen": True,
               "refused_untagged_disk": True, "untagged_disk_unchanged": True,
               "refused_wrong_format": True, "wrong_format_unchanged": True}
    (work / "result.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt))
    print(f"Run artifacts: {work}")


if __name__ == "__main__":
    main()
