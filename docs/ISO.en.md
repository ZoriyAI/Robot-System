# Robot X · Bootable ISO and VM Installation

[Русский](ISO.md) · [English documentation](README.md)

[Studio Installer](STUDIO.en.md) · [First Launch](QUICKSTART.en.md)

Use this ISO to try Robot X in a UEFI virtual machine and keep work on a separate writable disk. The ISO packages the bootloader, compressed system disk, and initial state disk. The tested host is Linux x86‑64 with QEMU. The CPU training workflow separately boots Ubuntu. [Compare the workflows](USER-GUIDE.en.md)

## Ready ISO and Build

Download `Robot-X-x86_64.iso` and `SHA256SUMS` from the same [release](https://github.com/ZoriyAI/Robot-System/releases). Put them together. From that folder, `sha256sum --check --ignore-missing SHA256SUMS` confirms the file matches. To build from source, install GCC, GNU binutils, qemu-img, Python 3.12+, and xorriso.

~~~bash
python3 -B build_iso.py
~~~

The ready `Robot-X-x86_64.iso` and its SHA256SUMS appear under `.runs/iso-…`. In Studio, the same command launches via **Install → Robot X → Build ISO**. To embed your own checklist, fill the field in the form or pass `--instructions` with a Markdown file.

## Installation from ISO

In Studio, open **Setup → Install Robot X from ISO**, enter the ISO path and choose **Install to virtual disks**. After verification, choose **Boot the installed VM**. When the workspace opens, add a note, end the session and reopen it from **Saved session**. The ISO creates fresh disks. To keep earlier work, reopen the previously saved disk.

For console installation, execute the following command and copy the launch command from its output.

~~~bash
python3 -B build_iso.py --import-iso /path/to/Robot-X-x86_64.iso
~~~

The import checks checksums and unpacks the system and working disks into a new directory. The installed VM boots from the virtual disk, allowing the ISO to be detached. Writing occurs to a separate `state.img`.

## Booting from Virtual DVD

For a trial boot, connect the ISO as a DVD in a UEFI VM and attach a separate writable VirtIO disk `state.img` from the unpacked set. The Robot X console operates via a serial port. Studio or the CLI on the host organizes the disk installation. This release's tested scenario uses QEMU/KVM and OVMF.
