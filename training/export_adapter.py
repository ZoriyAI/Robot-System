"""Verify a Training VM adapter and explicitly export it for Model Server."""

import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import subprocess
import sys


MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
MODEL_REVISION = "7ae557604adf67be50417f59c2c2f167def9a775"
BASE_FILES = {
    "config.json": "18e18afcaccafade98daf13a54092927904649e1dd4eba8299ab717d5d94ff45",
    "model.safetensors": "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe",
    "tokenizer.json": "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539",
    "tokenizer_config.json": "5b5d4f65d0acd3b2d56a35b56d374a36cbc1c8fa5cf3b3febbbfabf22f359583",
}
LLAMA_REVISION = "88405c1afe4557e6e90e078650d94d61a3a568aa"
ADAPTER_FILES = {"adapter_config.json", "adapter_model.safetensors"}


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_json(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must be a JSON object")
    return value


def compatibility(training_output, base):
    result = read_json(training_output / "result.json")
    if (result.get("model_revision") != MODEL_REVISION
            or result.get("model_sha256") != BASE_FILES["model.safetensors"]
            or result.get("adapter_reloaded") is not True):
        raise ValueError(f"Training receipt must identify the supported {MODEL} revision and a reloaded adapter.")
    if {entry.name for entry in base.iterdir()} != BASE_FILES.keys():
        raise ValueError("Select the four-file staging/model directory used by Training VM.")
    for name, expected in BASE_FILES.items():
        if sha256(base / name) != expected:
            raise ValueError(f"Base SHA-256 mismatch for {name}.")
    adapter = training_output / "adapter"
    config = read_json(adapter / "adapter_config.json")
    if (config.get("peft_type") != "LORA" or config.get("task_type") != "CAUSAL_LM"
            or config.get("r") != 8 or config.get("lora_alpha") != 16
            or config.get("use_dora") or config.get("use_rslora") or config.get("modules_to_save")
            or not isinstance(config.get("target_modules"), list)
            or sorted(config["target_modules"], key=str) != ["q_proj", "v_proj"]):
        raise ValueError("Unsupported adapter. Select the rank-8 Q/V LoRA exported by Training VM.")
    adapter_digest = sha256(adapter / "adapter_model.safetensors")
    if result.get("adapter_sha256") != adapter_digest:
        raise ValueError("Adapter SHA-256 does not match the training receipt.")
    return {"base_model": MODEL, "base_revision": MODEL_REVISION,
            "base_weights_sha256": BASE_FILES["model.safetensors"], "adapter_sha256": adapter_digest,
            "adapter_format": "PEFT safetensors", "status": "compatible"}


def export(training_output, base, source, exporter, destination):
    revision = subprocess.check_output(["git", "-C", source, "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", source, "status", "--porcelain"], text=True).strip()
    if revision != LLAMA_REVISION or dirty:
        raise ValueError("Use a clean llama.cpp b13171 source checkout at the pinned commit.")
    version = subprocess.run([exporter, "--version"], check=True, capture_output=True, text=True, timeout=20)
    if not re.search(r"commit 88405c1[0-9a-f]*\b", version.stdout + version.stderr):
        raise ValueError("The llama-export-lora executable must come from llama.cpp b13171.")
    destination.mkdir(mode=0o700)
    inputs = destination / "adapter-input"
    inputs.mkdir()
    for name in ADAPTER_FILES:
        (inputs / name).symlink_to(training_output / "adapter" / name)
    base_gguf = destination / "base-f16.gguf"
    adapter_gguf = destination / "adapter-f16.gguf"
    merged = destination / "model-with-lora-f16.gguf"
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    commands = (
        [sys.executable, source / "convert_hf_to_gguf.py", base, "--outtype", "f16", "--outfile", base_gguf],
        [sys.executable, source / "convert_lora_to_gguf.py", inputs, "--base", base, "--outtype", "f16", "--outfile", adapter_gguf],
        [exporter, "-m", base_gguf, "--lora", adapter_gguf, "-o", merged],
    )
    with (destination / "export.log").open("xb") as log:
        for command in commands:
            subprocess.run(command, check=True, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=600)
    return {"status": "exported", "llama_cpp_commit": LLAMA_REVISION, "format": "merged GGUF F16",
            "file": merged.name, "bytes": merged.stat().st_size, "sha256": sha256(merged)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training-output", type=Path, required=True, help="Directory with result.json and adapter/")
    parser.add_argument("--base", type=Path, required=True, help="Training payload staging/model directory")
    parser.add_argument("--llama-source", type=Path, help="Clean pinned llama.cpp checkout with converter dependencies")
    parser.add_argument("--llama-export-lora", type=Path, help="llama-export-lora executable built from that checkout")
    parser.add_argument("--export-to", type=Path, help="New directory for conversions and the merged model")
    args = parser.parse_args()
    export_args = (args.llama_source, args.llama_export_lora, args.export_to)
    if any(export_args) and not all(export_args):
        parser.error("Export requires --llama-source, --llama-export-lora and --export-to together.")
    try:
        training_output, base = args.training_output.resolve(), args.base.resolve()
        result = compatibility(training_output, base)
        if args.export_to:
            source, exporter, destination = (path.resolve() for path in export_args)
            result.update(export(training_output, base, source, exporter, destination))
            (destination / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"status": "refused", "reason": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
