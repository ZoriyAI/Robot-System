"""Compare full and assistant-only vocabulary projection on a fixed CPU SFT batch."""

import argparse
from itertools import islice
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter_ns

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

if __package__:
    from .sft_objective import IGNORE, InstructionObjective, supervised_scores
else:
    from sft_objective import IGNORE, InstructionObjective, supervised_scores


def full_scores(model, inputs, labels):
    wanted = labels[:, 1:]
    mask = wanted.ne(IGNORE)
    return model(**inputs, use_cache=False).logits[:, :-1, :][mask], wanted[mask]


def run_trial(model, inputs, labels, scores, *, capture_grad=False):
    model.zero_grad(set_to_none=True)
    start = perf_counter_ns()
    logits, expected = scores(model, inputs, labels)
    loss = torch.nn.functional.cross_entropy(logits, expected)
    loss.backward()
    elapsed = (perf_counter_ns() - start) / 1e6
    gradients = [p.grad.detach().clone() for p in model.parameters() if p.requires_grad] if capture_grad else []
    return {"elapsed_ms": elapsed, "loss": float(loss.detach())}, gradients


def sample(payload, repeats):
    affinity = sorted(os.sched_getaffinity(0))
    torch.set_num_threads(len(affinity))
    torch.set_num_interop_threads(1)
    torch.manual_seed(142)
    directory = payload / "model"
    tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
    objective = InstructionObjective(payload, tokenizer, {"max_sequence_length": 512, "epochs": 1}, 4)
    extra = " Before each test, keep the fixture configuration fixed and record the expected outcome." * 16
    extended = [(prompt + extra, answer) for prompt, answer in islice(objective.train_rows, 4)]
    inputs, labels = next(objective.batches(extended))
    base = AutoModelForCausalLM.from_pretrained(directory, dtype=torch.float32, local_files_only=True)
    model = get_peft_model(base, LoraConfig(r=8, lora_alpha=16, lora_dropout=0,
                                             target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
    first, reference = run_trial(model, inputs, labels, full_scores, capture_grad=True)
    second, sliced = run_trial(model, inputs, labels, supervised_scores, capture_grad=True)
    max_abs, residual, norm = 0.0, 0.0, 0.0
    for left, right in zip(reference, sliced, strict=True):
        error = (right - left).double()
        max_abs = max(max_abs, error.abs().max().item())
        residual += (error ** 2).sum().item()
        norm += (left.double() ** 2).sum().item()
    relative_l2 = (residual / norm) ** 0.5 if norm else float("inf")
    loss_delta = abs(first["loss"] - second["loss"])
    if relative_l2 > 1e-4 or loss_delta > 1e-5:
        raise ValueError(f"Projection differs from the FP32 reference: gradient L2 {relative_l2}, loss {loss_delta}.")
    methods = {"full": full_scores, "assistant_positions": supervised_scores}
    samples = {name: [] for name in methods}
    for turn in range(repeats):
        order = list(methods) if turn % 2 == 0 else list(reversed(methods))
        for name in order:
            stats, _ = run_trial(model, inputs, labels, methods[name])
            samples[name].append(stats)
    summary = {}
    for name, rows in samples.items():
        times = [row["elapsed_ms"] for row in rows]
        summary[name] = {"median_ms": median(times), "min_ms": min(times), "max_ms": max(times)}
    cpu = next(line.partition(":")[2].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    manifest = json.loads((payload / "manifest.json").read_text())
    return {"schema": "robot-system/sft-projection/v1", "cpu": cpu, "threads": len(affinity), "affinity": affinity,
            "model_revision": manifest["model_revision"], "model_sha256": manifest["sha256"]["model/model.safetensors"],
            "batch": len(extended), "dtype": "float32", "torch": torch.__version__,
            "projected_sequence_positions": {"full": inputs["input_ids"].shape[1],
                                             "assistant_positions": int(labels[:, 1:].ne(IGNORE).any(0).sum())},
            "loss_abs_delta": loss_delta, "gradient_max_abs_delta": max_abs, "gradient_relative_l2": relative_l2,
            "samples": samples, "summary": summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path, help="Staging folder of an offline JSONL SFT package")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.repetitions <= 20:
        parser.error("Choose one to twenty repetitions.")
    try:
        result = sample(args.payload, args.repetitions)
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(result, target, allow_nan=False, indent=2)
            target.write("\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
