"""Train and reload a CPU-only Qwen adapter with an independent four-way test."""

import argparse
import gc
import hashlib
import json
import os
from pathlib import Path
import random
import resource
from statistics import mean
from time import monotonic

import torch
if __package__:
    from .prepare_lora import checked_microbatch, model_identity, ram_preflight, weight_files
else:
    from prepare_lora import checked_microbatch, model_identity, ram_preflight, weight_files

CLASSES = {"status": " A", "diagnose": " B", "stop": " C", "checkpoint": " D"}
PROMPT = (
    "Классифицируй запрос к роботу. A — показать состояние, B — найти причину сбоя, "
    "C — прервать задачу, D — сохранить точку восстановления.\nЗапрос: {text}\nМетка:"
)
SEED = 142
BATCH = 4
EPOCHS = 4
LEARNING_RATE = 0.0005


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_corpus(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    splits = []
    seen = set()
    for name in ("train", "heldout"):
        split = []
        rows = data[name]
        if set(rows) != set(CLASSES) or len({len(values) for values in rows.values()}) != 1:
            raise ValueError(f"{name} must contain balanced classes")
        for index, label in enumerate(CLASSES):
            for text in rows[label]:
                normalized = " ".join(text.casefold().split())
                if not normalized or normalized in seen:
                    raise ValueError(f"Duplicate or empty utterance in {name}")
                seen.add(normalized)
                split.append((PROMPT.format(text=text), index))
        if not split:
            raise ValueError(f"{name} must contain utterances")
        splits.append(split)
    return splits


def batches(examples, tokenizer, batch_size=BATCH):
    for start in range(0, len(examples), batch_size):
        prompts, labels = zip(*examples[start:start + batch_size], strict=True)
        inputs = tokenizer(prompts, padding=True, return_tensors="pt")
        yield inputs, torch.tensor(labels)


def choice_logits(model, inputs, choices):
    return model(**inputs, use_cache=False, logits_to_keep=1).logits[:, -1, choices]


def evaluate(model, example_batches, choices):
    model.eval()
    correct, total = 0, 0

    def losses():
        nonlocal correct, total
        with torch.inference_mode():
            for inputs, targets in example_batches:
                logits = choice_logits(model, inputs, choices)
                correct += int((logits.argmax(dim=-1) == targets).sum())
                total += len(targets)
                yield from torch.nn.functional.cross_entropy(logits, targets, reduction="none").tolist()

    average = mean(losses())
    return {"examples": total, "correct": correct, "loss": round(average, 6)}


def report_phase(name):
    print(f"ROBOT_LORA_PHASE {name}", flush=True)


def accumulated_loss(model, inputs, targets, choices, microbatch):
    """Accumulate one logical batch; normalize by its actual example count."""
    count = len(targets)
    if microbatch >= count:
        loss = torch.nn.functional.cross_entropy(choice_logits(model, inputs, choices), targets)
        loss.backward()
        return loss.item()
    total = 0.0
    for start in range(0, count, microbatch):
        stop = min(start + microbatch, count)
        part = {name: value[start:stop] for name, value in inputs.items()}
        loss = torch.nn.functional.cross_entropy(
            choice_logits(model, part, choices), targets[start:stop], reduction="sum") / count
        loss.backward()
        total += loss.item()
    return total


def train(model, tokenizer, train_rows, choices, microbatch=BATCH):
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),
                                  lr=LEARNING_RATE)
    rng = random.Random(SEED)
    step_count = token_count = 0
    total_steps = EPOCHS * ((len(train_rows) + BATCH - 1) // BATCH)
    model.train()
    start = monotonic()
    for epoch in range(1, EPOCHS + 1):
        rng.shuffle(train_rows)
        for inputs, targets in batches(train_rows, tokenizer):
            optimizer.zero_grad(set_to_none=True)
            loss = accumulated_loss(model, inputs, targets, choices, microbatch)
            optimizer.step()
            token_count += int(inputs["attention_mask"].sum())
            step_count += 1
            print(f"ROBOT_LORA_STEP epoch={epoch} steps={step_count} total_steps={total_steps} last_loss={loss:.6f}",
                  flush=True)
        print(f"ROBOT_LORA_EPOCH epoch={epoch} steps={step_count} last_loss={loss:.6f}", flush=True)
    return {"elapsed_ms": round((monotonic() - start) * 1000), "steps": step_count,
            "input_tokens": token_count}


def main():
    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report_phase("verify_payload")
    manifest = json.loads((args.payload / "manifest.json").read_text())
    microbatch = checked_microbatch(manifest.get("microbatch", BATCH))
    activation_checkpointing = manifest.get("activation_checkpointing", False)
    if type(activation_checkpointing) is not bool:
        raise ValueError("activation_checkpointing must be boolean")
    model_path = args.payload / "model"
    weights = weight_files(model_path)
    weight_hashes = {name: manifest["sha256"][f"model/{name}"] for name in weights}
    model_sha, hash_kind = model_identity(weight_hashes)
    for name, wanted in manifest["sha256"].items():
        path = args.payload / name
        if sha256(path) != wanted:
            raise ValueError(f"Payload checksum mismatch: {name}")
    report_phase("prepare_data")
    corpus_path = args.payload / "intents.json"
    train_rows, heldout_rows = load_corpus(corpus_path)
    args.output.mkdir(parents=True, exist_ok=False)
    threads = len(os.sched_getaffinity(0))
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    torch.manual_seed(SEED)
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True, padding_side="left")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    encoded_classes = [tokenizer.encode(choice, add_special_tokens=False) for choice in CLASSES.values()]
    if any(len(items) != 1 for items in encoded_classes):
        raise ValueError("Every output label must be one token")
    choices = torch.tensor([items[0] for items in encoded_classes])
    # Re-tokenize one evaluation batch at a time instead of retaining all tensors.
    def heldout_batches():
        return batches(heldout_rows, tokenizer, microbatch)

    report_phase("load_model")
    config = json.loads((model_path / "config.json").read_text())
    memory = ram_preflight(config, Path("/proc/meminfo").read_text())
    print("ROBOT_LORA_MEMORY " + json.dumps(memory), flush=True)
    base = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.float32, local_files_only=True)
    model = get_peft_model(base, LoraConfig(r=8, lora_alpha=16, lora_dropout=0,
                                             target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    if not 0 < trainable < total:
        raise ValueError("Expected the base model to be frozen and the adapter trainable")
    report_phase("evaluate_before")
    before = evaluate(model, heldout_batches(), choices)
    report_phase("training")
    if activation_checkpointing:
        base.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    timings = train(model, tokenizer, train_rows, choices, microbatch)
    if activation_checkpointing:
        base.gradient_checkpointing_disable()
    report_phase("evaluate_after")
    after = evaluate(model, heldout_batches(), choices)
    report_phase("save_adapter")
    adapter = args.output / "adapter"
    model.save_pretrained(adapter)
    del model, base
    gc.collect()
    report_phase("reload_adapter")
    fresh_base = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.float32, local_files_only=True)
    restored = PeftModel.from_pretrained(fresh_base, adapter, local_files_only=True)
    report_phase("verify_adapter")
    if evaluate(restored, heldout_batches(), choices) != after:
        raise RuntimeError("Reloaded adapter differs on the held-out evaluation")
    if any(sha256(model_path / name) != expected for name, expected in weight_hashes.items()):
        raise RuntimeError("Base model was modified")
    result = {
        **timings, "seed": SEED, "epochs": EPOCHS, "batch": BATCH, "microbatch": microbatch,
        "threads": threads, "train_examples": len(train_rows),
        "activation_checkpointing": activation_checkpointing, "ram_preflight": memory,
        "model_revision": manifest["model_revision"], "total_parameters": total,
        "trainable_parameters": trainable, "heldout_before": before, "heldout_after": after,
        "adapter_reloaded": True, "adapter_sha256": sha256(adapter / "adapter_model.safetensors"),
        "model_sha256": model_sha, "model_hash_kind": hash_kind, "model_weight_sha256": weight_hashes,
        "corpus_sha256": manifest["sha256"]["intents.json"],
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    (args.output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print("ROBOT_LORA_RESULT " + json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
