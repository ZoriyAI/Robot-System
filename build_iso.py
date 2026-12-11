"""Build a Robot X UEFI ISO or import it into new virtual disks."""

import argparse
from datetime import datetime, timezone
import hashlib
import lzma
from pathlib import Path
import shutil
import subprocess
import sys

from boot_kernel import ROOT, build, seed_state, source_identity
from robot_journal import VALID_STATE_SIZES
from install import digest

MAX_DISK_BYTES = 600 * 1024 * 1024
MAX_ISO_BYTES = 32 * 1024 * 1024


def fresh_run():
    output = ROOT / ".runs" / datetime.now(timezone.utc).strftime("iso-%Y%m%dT%H%M%S%fZ")
    output.mkdir(mode=0o700, parents=True)
    print(f"ISO artifacts: {output}", flush=True)
    return output


def make_iso(run, instructions):
    build_id, _ = source_identity()
    _, disk = build(run, build_id)
    contents = run / "iso-content"
    contents.mkdir()
    state = contents / "state.img"
    seed_state(state, instructions)
    esp = contents / "efi.img"
    # The El Torito catalog can describe the complete compact FAT image.
    subprocess.run(["qemu-img", "convert", "-f", "vvfat", "-O", "raw",
                    f"fat:floppy:{run / 'esp'}", str(esp)], check=True)
    payload = contents / "robot-kernel.img.xz"
    with disk.open("rb") as source, lzma.open(payload, "xb", preset=1) as output:
        shutil.copyfileobj(source, output, 1024 * 1024)
    sums = contents / "SHA256SUMS"
    sums.write_text("".join(f"{digest(path)}  {path.name}\n" for path in (disk, state)))
    (contents / "README.txt").write_text(
        "Robot X x86-64 UEFI virtual DVD\n"
        "Use build_iso.py --import-iso to install new virtual disks from this image.\n"
        "For a live boot, attach a copy of state.img as a writable VirtIO block disk.\n"
        "Documentation: https://github.com/ZoriyAI/Robot-System/blob/main/docs/ISO.md\n"
    )
    iso = run / "Robot-X-x86_64.iso"
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "VIEWFINDER_X64", "-R", "-J",
                    "-e", "efi.img", "-no-emul-boot", "-o", str(iso), str(contents)],
                   check=True)
    (run / "SHA256SUMS").write_text(f"{digest(iso)}  {iso.name}\n")
    print(f"Bootable UEFI ISO: {iso}")


def import_iso(run, iso):
    if not iso.is_file() or not 1 <= iso.stat().st_size <= MAX_ISO_BYTES:
        raise ValueError("Select a regular Robot X ISO file no larger than 32 MiB")
    contents = run / "iso-extracted"
    contents.mkdir()
    for name in ("robot-kernel.img.xz", "state.img", "SHA256SUMS"):
        subprocess.run(["xorriso", "-osirrox", "on", "-indev", str(iso), "-extract", f"/{name}",
                        str(contents / name)], check=True, stdout=subprocess.DEVNULL)
        member = contents / name
        if member.is_symlink() or not member.is_file():
            raise ValueError(f"Expected a regular ISO payload file: {name}")
    expected = dict(line.split()[::-1] for line in (contents / "SHA256SUMS").read_text().splitlines())
    disk = run / "robot-kernel.img"
    length = 0
    with lzma.open(contents / "robot-kernel.img.xz", "rb") as source, disk.open("xb") as target:
        hashed = hashlib.sha256()
        while chunk := source.read(1024 * 1024):
            length += len(chunk)
            if length > MAX_DISK_BYTES:
                raise ValueError("Unexpected Robot X virtual disk size")
            hashed.update(chunk)
            if chunk.strip(b"\0"):
                target.write(chunk)
            else:
                target.seek(len(chunk), 1)
        target.truncate()
    seed = contents / "state.img"
    if (length == 0 or hashed.hexdigest() != expected.get(disk.name)
            or seed.stat().st_size not in VALID_STATE_SIZES or digest(seed) != expected.get(seed.name)):
        raise ValueError("Robot X ISO payload failed SHA-256 or size verification")
    state = run / "state.img"
    shutil.copyfile(seed, state)
    (run / "vm-ready").write_text(expected[disk.name] + "\n")
    print(f"Installed VM disks: {run}\n")
    print(f"Start with {sys.executable} -B {ROOT / 'boot_kernel.py'} --interactive --prepared-vm {run}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--instructions", type=Path, help="Seed a new ISO with this Markdown boot checklist")
    options.add_argument("--import-iso", type=Path, help="Install virtual disks into a new local run directory")
    args = parser.parse_args()
    try:
        run = fresh_run()
        if args.import_iso:
            import_iso(run, args.import_iso.resolve())
        else:
            make_iso(run, args.instructions or ROOT / "BOOT_CHECKLIST.md")
    except (OSError, ValueError, lzma.LZMAError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
