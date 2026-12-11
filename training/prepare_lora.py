"""Build a read-only, offline benchmark ISO from an unpacked CPU wheel target and model."""

import argparse
import hashlib
from importlib.metadata import distributions
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile


TRAINING = Path(__file__).resolve().parent
MODEL_FILES = ("config.json", "tokenizer.json", "tokenizer_config.json", "model.safetensors")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True, help="CPython 3.12 x86-64 CPU wheel target directory")
    parser.add_argument("--model-dir", type=Path, required=True, help="Local Qwen2 snapshot with one safetensors file")
    parser.add_argument("--revision", required=True, help="Exact 40-character upstream snapshot hash")
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory for the payload and ISO")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        parser.error("Pass the complete upstream model revision")
    versions = {item.metadata["Name"].lower(): item.version for item in distributions(path=[str(args.packages)])}
    if not versions.get("torch", "").endswith("+cpu") or not {"transformers", "peft", "accelerate"} <= versions.keys():
        parser.error("Package target must include CPU-only PyTorch, Transformers, PEFT and Accelerate")
    if json.loads((args.model_dir / "config.json").read_text()).get("model_type") != "qwen2":
        parser.error("The benchmark requires a local Qwen2 model")
    output = args.output_dir.resolve()
    output.mkdir(mode=0o700)
    staging = output / "staging"
    (staging / "model").mkdir(parents=True)
    for name in MODEL_FILES:
        shutil.copyfile(args.model_dir / name, staging / "model" / name)
    for name in ("benchmark_lora.sh", "lora_benchmark.py", "lora_checkpoint.py", "intents.json"):
        shutil.copyfile(TRAINING / name, staging / name)
    with tarfile.open(staging / "python.tar.gz", "w:gz", compresslevel=3) as archive:
        archive.add(args.packages.resolve(), arcname=".")
    files = sorted(item for item in staging.rglob("*") if item.is_file())
    manifest = {"model_revision": args.revision, "packages": versions,
                "sha256": {str(file.relative_to(staging)): sha256(file) for file in files}}
    (staging / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    payload = output / "lora-cpu.iso"
    iso_level = ["-iso-level", "3"] if any(file.stat().st_size >= 2 * 1024**3 for file in files) else []
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", *iso_level, "-o", str(payload),
                    "-V", "ROBOTCPU", "-rock", "-joliet", str(staging)], check=True)
    print(payload, sha256(payload))


if __name__ == "__main__":
    main()
