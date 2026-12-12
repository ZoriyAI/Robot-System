"""Assemble and exercise a Robot-System preview directly from a checked-out commit."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
from selectors import DefaultSelector, EVENT_READ
import shutil
import signal
import subprocess
import sys
from urllib.request import urlopen
from urllib.parse import urljoin
from zipfile import ZipFile


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify_studio(root):
    with subprocess.Popen([sys.executable, "-B", "studio.py"], cwd=root, stdout=subprocess.PIPE, text=True) as studio:
        try:
            with DefaultSelector() as reader:
                reader.register(studio.stdout, EVENT_READ)
                if not reader.select(timeout=15):
                    raise RuntimeError("Viewfinder Studio did not report a local listening address.")
                address = studio.stdout.readline().strip().removeprefix("Viewfinder Studio: ")
            if not re.fullmatch(r"http://127\.0\.0\.1:\d+", address):
                raise RuntimeError("Viewfinder Studio did not bind to its expected loopback address.")
            with urlopen(address, timeout=15) as response:
                page = response.read(1024 * 1024).decode("utf-8")
            if '<html lang="en">' not in page or "Continue CPU training" not in page:
                raise RuntimeError("The archive did not open the expected English Studio page.")
        finally:
            if studio.poll() is None:
                studio.send_signal(signal.SIGINT)
                try:
                    studio.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    studio.kill()
                    studio.wait()
                    raise


def release_notes(root, path, tag):
    text = path.read_text(encoding="utf-8")
    heading = re.escape(tag.removeprefix("v"))
    notes = re.search(rf"^## {heading}(?=\s)[^\n]*\n(.+?)(?=^## |\Z)", text, re.M | re.S)
    if notes is None:
        raise ValueError(f"Missing release information for {tag} in {path.name}.")
    folder = path.parent.relative_to(root).as_posix().removeprefix(".").lstrip("/")
    page = f"https://github.com/ZoriyAI/Robot-System/blob/{tag}/"
    if folder:
        page += folder + "/"
    return re.sub(r"\]\((?![a-z]+:|[#/])([^\s)]+)\)",
                  lambda match: f"]({urljoin(page, match[1])})", notes[1].strip())


def assemble(source, commit, tag, kit, lab, accel):
    if not re.fullmatch(r"v0\.2\.0-(preview|rc)\.[1-9]\d*", tag):
        raise ValueError("Use a numbered v0.2.0-preview or v0.2.0-rc tag.")
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or git(source, "rev-parse", "HEAD") != commit:
        raise ValueError("The checked-out source is not the full expected commit.")

    kit.mkdir()
    lab.mkdir()
    archive = kit / "Viewfinder-Studio-linux-x86_64.zip"
    with archive.open("xb") as stream:
        subprocess.run(["git", "-C", str(source), "archive", "--format=zip", "--prefix=Viewfinder-Studio/", commit],
                       stdout=stream, check=True, timeout=90)
    with ZipFile(archive) as package:
        package.extractall(lab)
    extracted = lab / "Viewfinder-Studio"
    docs = extracted / "docs"
    history = json.loads((docs / "RELEASE-PERFORMANCE.json").read_text(encoding="utf-8"))
    if history["releases"][-1]["tag"] != tag:
        raise ValueError("The showcase and the requested release use different tags.")
    english = release_notes(extracted, extracted / "CHANGELOG.md", tag)
    russian = release_notes(extracted, docs / "CHANGELOG.ru.md", tag)
    (kit / "RELEASE-NOTES.md").write_text(f"{english}\n\n## По-русски\n\n{russian}\n", encoding="utf-8")

    # Import the exact code that users receive inside the archive.
    sys.path.insert(0, str(extracted))
    sys.dont_write_bytecode = True
    from boot_kernel import boot, source_identity
    from build_iso import import_iso, make_iso

    built = lab / "build"
    installed = lab / "installed"
    first = lab / "first"
    reopen = lab / "r"
    for directory in (built, installed, first, reopen):
        directory.mkdir()
    make_iso(built, extracted / "BOOT_CHECKLIST.md")
    iso = kit / "Robot-X-x86_64.iso"
    shutil.copyfile(built / iso.name, iso)
    shutil.copyfile(built / "iso-content/state.img", kit / "Robot-X-state.img")
    import_iso(installed, iso)
    identity, _ = source_identity()
    disk, state = installed / "robot-kernel.img", installed / "state.img"
    _, _, saved = boot(first, disk, state, identity, False, accel=accel)
    disk_hash = digest(state)
    _, _, recovery = boot(reopen, disk, state, identity, False, saved, accel=accel)
    if not all(recovery.values()) or digest(state) != disk_hash:
        raise RuntimeError("Cold recovery failed or unexpectedly changed the saved disk.")
    verify_studio(extracted)

    for source_name, public_name in (("complete.html", "Robot-System-Presentation.html"),
                                     ("complete.ru.html", "Robot-System-Presentation.ru.html")):
        page = (extracted / "presentation" / source_name).read_text(encoding="utf-8")
        download = f"https://github.com/ZoriyAI/Robot-System/releases/download/{tag}/"
        page = re.sub(r'href="\.\./docs/assets/([a-z0-9-]+\.(?:en|ru)\.gif)"',
                      lambda match: f'href="{download}{match[1]}"', page)
        (kit / public_name).write_text(page, encoding="utf-8")
    for pattern in ("*-RESULTS.json", "*-STARTUP.json", "CPU-LORA.csv", "RELEASE-PERFORMANCE.json", "ROBOT-X-PAIRED-RESPONSE.json"):
        for sample in sorted(docs.glob(pattern)):
            shutil.copyfile(sample, kit / sample.name)
    for stem in ("studio-first-launch", "studio-training-live", "robot-x-console-recovery", "robot-x-pending",
                 "agent-journal-replay", "model-server-panel", "model-client-wait",
                 "model-hub-capacity", "model-hub-hybrid", "journal-write", "cluster-node32", "cluster-flow"):
        for media in sorted((docs / "assets").glob(stem + ".*")):
            if media.suffix in (".png", ".mp4", ".gif"):
                shutil.copyfile(media, kit / media.name)
    catalogue = json.loads((extracted / "presentation" / "demonstrations.json").read_text(encoding="utf-8"))
    for record in catalogue:
        for language in ("en", "ru"):
            filename = f"{record['id']}.{language}.gif"
            shutil.copyfile(docs / "assets" / filename, kit / filename)
    subprocess.run([sys.executable, "-B", "build_release_sbom.py", "--tag", tag, "--output",
                    str(kit / "Robot-System.cdx.json")], cwd=extracted, check=True, timeout=120)
    verification = {"source_commit": commit, "tag": tag, "accelerator": accel,
                    "archive_launch": True, "archive_language": "en", "iso_install": True,
                    "kernel_build_id": identity, "cold_recovery": recovery, "recovery_disk_unchanged": True,
                    "test_result": "pass"}
    (kit / "PREVIEW-VERIFICATION.json").write_text(json.dumps(verification, indent=2) + "\n", encoding="utf-8")
    manifest = "".join(f"{digest(file)}  {file.name}\n" for file in sorted(kit.iterdir()))
    (kit / "SHA256SUMS").write_text(manifest, encoding="utf-8")
    print(json.dumps(verification, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--accel", choices=("kvm", "tcg"), default="tcg")
    args = parser.parse_args()
    assemble(Path.cwd(), args.commit, args.tag, args.output.resolve(), args.work.resolve(), args.accel)


if __name__ == "__main__":
    main()
