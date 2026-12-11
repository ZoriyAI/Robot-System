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
MODEL_FILES = ("config.json", "tokenizer.json", "tokenizer_config.json")
WEIGHT_INDEX = "model.safetensors.index.json"
SINGLE_WEIGHT = "model.safetensors"
SHARD_PATTERN = re.compile(r"model-(\d{5})-of-(\d{5})\.safetensors")


def weight_files(model_dir):
    """Select exactly the local files named by the safetensors index."""
    index = model_dir / WEIGHT_INDEX
    single = model_dir / SINGLE_WEIGHT
    if index.exists():
        if single.exists():
            raise ValueError("Ambiguous snapshot: both single and indexed weights")
        mapping = json.loads(index.read_text(encoding="utf-8"))
        mapping = mapping.get("weight_map") if isinstance(mapping, dict) else None
        if not isinstance(mapping, dict) or not mapping:
            raise ValueError("Missing or empty weight_map in safetensors index")
        shards, positions, totals = set(), set(), set()
        for value in mapping.values():
            match = SHARD_PATTERN.fullmatch(value) if isinstance(value, str) else None
            if not match:
                raise ValueError("Invalid local safetensors shard filename")
            position, total = map(int, match.groups())
            if not 1 <= position <= total:
                raise ValueError("Invalid shard position")
            shards.add(value)
            positions.add(position)
            totals.add(total)
        if len(totals) != 1 or len(positions) != next(iter(totals)):
            raise ValueError("Incomplete or inconsistent safetensors index")
        names = (WEIGHT_INDEX, *sorted(shards))
    else:
        names = (SINGLE_WEIGHT,)
    for name in names:
        path = model_dir / name
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"Missing or empty model file: {name}")
    return names


def model_identity(hashes):
    """Keep historical single-file SHA; distinguish a sharded aggregate."""
    if set(hashes) == {SINGLE_WEIGHT}:
        return hashes[SINGLE_WEIGHT], "single_file_sha256"
    encoded = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest(), "weight_file_manifest_sha256"


def checked_microbatch(value):
    if type(value) is not int or value not in (1, 2, 4):
        raise ValueError("microbatch must be 1, 2 or 4")
    return value


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True, help="CPython 3.12 x86-64 CPU wheel target directory")
    parser.add_argument("--model-dir", type=Path, required=True, help="Local Qwen2 snapshot with single or indexed safetensors weights")
    parser.add_argument("--microbatch", type=int, choices=(1, 2, 4), default=4,
                        help="Examples per forward/backward pass; effective batch remains 4")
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
    names = (*MODEL_FILES, *weight_files(args.model_dir))
    for name in names:
        if not (args.model_dir / name).is_file():
            parser.error(f"Missing snapshot file: {name}")
    output = args.output_dir.resolve()
    output.mkdir(mode=0o700)
    staging = output / "staging"
    (staging / "model").mkdir(parents=True)
    for name in names:
        shutil.copyfile(args.model_dir / name, staging / "model" / name)
    for name in ("benchmark_lora.sh", "lora_benchmark.py", "prepare_lora.py", "intents.json"):
        shutil.copyfile(TRAINING / name, staging / name)
    with tarfile.open(staging / "python.tar.gz", "w:gz", compresslevel=3) as archive:
        archive.add(args.packages.resolve(), arcname=".")
    files = sorted(item for item in staging.rglob("*") if item.is_file())
    manifest = {"model_revision": args.revision, "packages": versions,
                "microbatch": checked_microbatch(args.microbatch),
                "sha256": {str(file.relative_to(staging)): sha256(file) for file in files}}
    (staging / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    payload = output / "lora-cpu.iso"
    iso_level = ["-iso-level", "3"] if any(file.stat().st_size >= 2 * 1024**3 for file in files) else []
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", *iso_level, "-o", str(payload),
                    "-V", "ROBOTCPU", "-rock", "-joliet", str(staging)], check=True)
    print(payload, sha256(payload))


if __name__ == "__main__":
    main()
