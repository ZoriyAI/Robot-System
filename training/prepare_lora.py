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


def fp32_qwen2_floor(config):
    """Lower bound for dense Qwen2 FP32 resident weights, not total training RSS."""
    if config.get("model_type") != "qwen2" or config.get("quantization_config"):
        raise ValueError("Expected unquantized dense Qwen2 for CPU FP32 training")
    keys = ("hidden_size", "intermediate_size", "num_hidden_layers", "vocab_size",
            "num_attention_heads")
    dimensions = [config.get(key) for key in keys]
    if any(type(n) is not int or n <= 0 for n in dimensions):
        raise ValueError("Invalid Qwen2 model dimensions")
    hidden, intermediate, layers, vocab, heads = dimensions
    kv_heads = config.get("num_key_value_heads", heads)
    head_dim = config.get("head_dim", hidden // heads)
    if (type(kv_heads) is not int or kv_heads <= 0 or kv_heads > heads
            or heads % kv_heads or type(head_dim) is not int or head_dim <= 0):
        raise ValueError("Invalid Qwen2 attention dimensions")
    # Q/K/V/O and gate/up/down matrices; omit all biases, norms, adapters
    # and even the LM head (which may share the embedding).
    attention = 2 * hidden * head_dim * (heads + kv_heads)
    mlp = 3 * hidden * intermediate
    return 4 * (vocab * hidden + layers * (attention + mlp))


def ram_preflight(config, meminfo):
    """Reject insufficient currently available RAM for this no-offload path."""
    values = {}
    for key in ("MemTotal", "MemAvailable"):
        match = re.search(r"^" + key + r":\s+(\d+)\s+kB\s*$", meminfo, re.M)
        if not match:
            raise ValueError(f"Cannot determine guest {key}")
        values[key] = int(match[1]) * 1024
    floor = fp32_qwen2_floor(config)
    report = {"fp32_weight_floor_bytes": floor, "ram_total_bytes": values["MemTotal"],
              "ram_available_bytes": values["MemAvailable"]}
    if floor > min(values.values()):
        raise ValueError(f"Insufficient available RAM for resident FP32 base weights: "
                         f"need at least {floor / 1024**3:.2f} GiB; "
                         f"available {values['MemAvailable'] / 1024**3:.2f} GiB. "
                         "Increase guest RAM or choose a smaller model; "
                         "activations and optimizer require extra memory.")
    return report


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, required=True, help="CPython 3.12 x86-64 CPU wheel target directory")
    parser.add_argument("--model-dir", type=Path, required=True, help="Local Qwen2 snapshot with single or indexed safetensors weights")
    parser.add_argument("--microbatch", type=int, choices=(1, 2, 4), default=4,
                        help="Examples per forward/backward pass; effective batch remains 4")
    parser.add_argument("--activation-checkpointing", action="store_true",
                        help="Recompute activations during backward to trade speed for RAM")
    parser.add_argument("--revision", required=True, help="Exact 40-character upstream snapshot hash")
    parser.add_argument("--output-dir", type=Path, required=True, help="New directory for the payload and ISO")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        parser.error("Pass the complete upstream model revision")
    versions = {item.metadata["Name"].lower(): item.version for item in distributions(path=[str(args.packages)])}
    if not versions.get("torch", "").endswith("+cpu") or not {"transformers", "peft", "accelerate"} <= versions.keys():
        parser.error("Package target must include CPU-only PyTorch, Transformers, PEFT and Accelerate")
    config = json.loads((args.model_dir / "config.json").read_text())
    floor = fp32_qwen2_floor(config)
    print(f"FP32 resident weight lower bound: {floor / 1024**3:.2f} GiB "
          "(additional training memory required)", flush=True)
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
                "activation_checkpointing": args.activation_checkpointing,
                "sha256": {str(file.relative_to(staging)): sha256(file) for file in files}}
    (staging / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    payload = output / "lora-cpu.iso"
    iso_level = ["-iso-level", "3"] if any(file.stat().st_size >= 2 * 1024**3 for file in files) else []
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", *iso_level, "-o", str(payload),
                    "-V", "ROBOTCPU", "-rock", "-joliet", str(staging)], check=True)
    print(payload, sha256(payload))


if __name__ == "__main__":
    main()
