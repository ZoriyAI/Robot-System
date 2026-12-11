# Robot X · Bootable ISO and VM Installation

[Русский](ISO.md) · [English documentation](README.en.md)

[Studio Installer](STUDIO.en.md) · [First Launch](QUICKSTART.en.md)

Robot X is built into an ISO for x86‑64 UEFI. Inside the ISO lie the bootloader, a startup memory disk, and a compressed system disk. The image serves as a virtual installation medium for Robot X. A separate Ubuntu training profile is created in [Studio](STUDIO.en.md#fine-tuning).

## Ready ISO and Build

Download `Robot-X-x86_64.iso` from the [beta release](https://github.com/ZoriyAI/Robot-System/releases) and verify its SHA‑256 using the file from the same release. To build from source, you require GCC, binutils, qemu-img, Python 3.12+, and xorriso.

~~~bash
python3 -B build_iso.py
~~~

The ready `Robot-X-x86_64.iso` and its SHA256SUMS appear under `.runs/iso-…`. In Studio, the same command launches via **Install → Robot X → Build ISO**. To embed your own checklist, fill the field in the form or pass `--instructions` with a Markdown file.

## Installation from ISO

In Studio, open **Install → Install Robot X from ISO**, provide the path to the ISO, and click **Install to Virtual Disks**. After verification, click **Launch Installed VM**.

For console installation, execute the following command and copy the launch command from its output.

~~~bash
python3 -B build_iso.py --import-iso /path/to/Robot-X-x86_64.iso
~~~

The import checks checksums and unpacks the system and working disks into a new directory. The installed VM boots from the virtual disk, allowing the ISO to be detached. Writing occurs to a separate `state.img`.

## Booting from Virtual DVD

For a trial boot, connect the ISO as a DVD in a UEFI VM and attach a separate writable VirtIO disk `state.img` from the unpacked set. The Robot X console operates via a serial port. Studio or the CLI on the host organizes the disk installation. This release's tested scenario uses QEMU/KVM and OVMF.
