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

if __package__:
    from .sft_corpus import DEFAULT_SEED, read_splits, training_seed
else:
    from sft_corpus import DEFAULT_SEED, read_splits, training_seed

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
    parser.add_argument("--train-jsonl", type=Path, help="Local instruction/response training split")
    parser.add_argument("--eval-jsonl", type=Path, help="Independent instruction/response held-out split")
    parser.add_argument("--max-sequence-length", type=int, default=256, help="SFT sequence length (32–512)")
    parser.add_argument("--sft-epochs", type=int, default=4, help="SFT epochs (1–10)")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Optimizer and shuffle seed (default 142)")
    args = parser.parse_args()
    try:
        seed = training_seed(args.seed)
    except ValueError as error:
        parser.error(str(error))
    if not re.fullmatch(r"[0-9a-f]{40}", args.revision):
        parser.error("Pass the complete upstream model revision")
    versions = {item.metadata["Name"].lower(): item.version for item in distributions(path=[str(args.packages)])}
    if not versions.get("torch", "").endswith("+cpu") or not {"transformers", "peft", "accelerate"} <= versions.keys():
        parser.error("Package target must include CPU-only PyTorch, Transformers, PEFT and Accelerate")
    if json.loads((args.model_dir / "config.json").read_text()).get("model_type") != "qwen2":
        parser.error("The benchmark requires a local Qwen2 model")
    if bool(args.train_jsonl) != bool(args.eval_jsonl):
        parser.error("Supply both --train-jsonl and --eval-jsonl for instruction fine-tuning.")
    if not args.train_jsonl and (args.max_sequence_length != 256 or args.sft_epochs != 4):
        parser.error("Sequence length and SFT epochs require both JSONL splits.")
    objective = {}
    if args.train_jsonl:
        if not 32 <= args.max_sequence_length <= 512 or not 1 <= args.sft_epochs <= 10:
            parser.error("Use 32–512 tokens per example and 1–10 epochs.")
        try:
            read_splits(args.train_jsonl, args.eval_jsonl)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        objective = {"mode": "instruction-sft", "max_sequence_length": args.max_sequence_length,
                     "epochs": args.sft_epochs}
    output = args.output_dir.resolve()
    output.mkdir(mode=0o700)
    staging = output / "staging"
    (staging / "model").mkdir(parents=True)
    for name in MODEL_FILES:
        shutil.copyfile(args.model_dir / name, staging / "model" / name)
    for name in ("benchmark_lora.sh", "lora_benchmark.py", "lora_checkpoint.py", "intents.json",
                 "sft_corpus.py", "sft_objective.py"):
        shutil.copyfile(TRAINING / name, staging / name)
    counts = None
    if objective:
        shutil.copyfile(args.train_jsonl, staging / "train.jsonl")
        shutil.copyfile(args.eval_jsonl, staging / "heldout.jsonl")
        train_rows, heldout_rows = read_splits(staging / "train.jsonl", staging / "heldout.jsonl")
        counts = {"train": len(train_rows), "heldout": len(heldout_rows)}
    with tarfile.open(staging / "python.tar.gz", "w:gz", compresslevel=3) as archive:
        archive.add(args.packages.resolve(), arcname=".")
    files = sorted(item for item in staging.rglob("*") if item.is_file())
    manifest = {"model_revision": args.revision, "packages": versions, "seed": seed,
                "sha256": {str(file.relative_to(staging)): sha256(file) for file in files}}
    if objective:
        manifest["objective"] = objective
    (staging / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    payload = output / "lora-cpu.iso"
    iso_level = ["-iso-level", "3"] if any(file.stat().st_size >= 2 * 1024**3 for file in files) else []
    subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", *iso_level, "-o", str(payload),
                    "-V", "ROBOTCPU", "-rock", "-joliet", str(staging)], check=True)
    digest = sha256(payload)
    report = {"schema_version": 1, "iso": payload.name, "sha256": digest,
              "model_revision": args.revision, "examples": counts, "training": objective, "seed": seed}
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Training package artifacts: {output}", flush=True)
    print(payload, digest)


if __name__ == "__main__":
    main()
