"""Generate a cloud-init recipe for a verified Robot-System release on Ubuntu."""

import argparse
import re
from textwrap import indent


def recipe(tag, digest, compact=False):
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-(?:rc|preview)\.\d+)?", tag):
        raise ValueError("Enter an exact Robot-System release tag.")
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Enter the Linux ZIP SHA-256 from that release.")
    url = f"https://github.com/ZoriyAI/Robot-System/releases/download/{tag}/Viewfinder-Studio-linux-x86_64.zip"
    installer = f"""#!/usr/bin/python3
from hashlib import file_digest
from pathlib import Path
import subprocess
from tempfile import mkdtemp
from urllib.request import urlopen
from zipfile import ZipFile

root = Path(mkdtemp(prefix="robot-system-cloud-", dir="/var/lib"))
archive = root / "studio.zip"
limit = 256 * 1024**2
with urlopen({url!r}, timeout=60) as response, archive.open("xb") as output:
    while block := response.read(1024**2):
        limit -= len(block)
        if limit < 0:
            raise ValueError("The released archive exceeds the expected size limit.")
        output.write(block)
with archive.open("rb") as stream:
    if file_digest(stream, "sha256").hexdigest() != {digest!r}:
        raise ValueError("The Robot-System release archive failed SHA-256 verification.")
with ZipFile(archive) as source:
    for name in source.namelist():
        entry = Path(name)
        if entry.is_absolute() or ".." in entry.parts:
            raise ValueError("The release archive contains an unsafe path.")
    source.extractall(root / "release")
installers = list((root / "release").glob("*/install.py"))
if len(installers) != 1:
    raise ValueError("The release does not have the expected installer layout.")
command = ["python3", "-B", str(installers[0]), "model-server"]
options = subprocess.check_output(command + ["--help"], text=True, timeout=20)
if "--compute" in options:
    command += ["--compute", "auto"]
subprocess.run(command + ["--guest-install"] + {["--compact-guest"] if compact else []!r}, check=True)
"""
    return ("#cloud-config\nwrite_files:\n"
            "  - path: /usr/local/sbin/robot-system-first-boot\n"
            "    owner: root:root\n    permissions: '0750'\n    content: |\n" + indent(installer, "      ") +
            "runcmd:\n  - [/usr/local/sbin/robot-system-first-boot]\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("sha256")
    parser.add_argument("--compact-guest", action="store_true", help="Use the small-model profile on 16 GiB")
    args = parser.parse_args()
    try:
        print(recipe(args.tag, args.sha256, args.compact_guest), end="")
    except ValueError as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
