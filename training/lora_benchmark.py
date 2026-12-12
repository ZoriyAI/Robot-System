"""Train and reload a CPU-only Qwen adapter with an independent four-way test."""

import argparse
import fcntl
from functools import partial
import gc
import hashlib
from importlib.metadata import version
from itertools import batched
import json
import os
from pathlib import Path
import random
import resource
from statistics import mean
import tempfile
from time import monotonic

import torch
from peft import LoraConfig, PeftModel, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

if __package__:
    from .lora_checkpoint import Progress, load_checkpoint, save_checkpoint, sync_directory
    from .sft_corpus import DEFAULT_SEED, training_seed
else:
    from lora_checkpoint import Progress, load_checkpoint, save_checkpoint, sync_directory
    from sft_corpus import DEFAULT_SEED, training_seed

CLASSES = {"status": " A", "diagnose": " B", "stop": " C", "checkpoint": " D"}
PROMPT = (
    "Классифицируй запрос к роботу. A — показать состояние, B — найти причину сбоя, "
    "C — прервать задачу, D — сохранить точку восстановления.\nЗапрос: {text}\nМетка:"
)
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


def batches(examples, tokenizer):
    for rows in batched(examples, BATCH):
        prompts, labels = zip(*rows, strict=True)
        inputs = tokenizer(prompts, padding=True, return_tensors="pt")
        yield inputs, torch.tensor(labels)


def choice_logits(model, inputs, choices):
    return model(**inputs, use_cache=False, logits_to_keep=1).logits[:, -1, choices]


def evaluate(model, example_batches, choices):
    model.eval()
    losses, correct, total = [], 0, 0
    with torch.inference_mode():
        for inputs, targets in example_batches:
            logits = choice_logits(model, inputs, choices)
            losses.extend(torch.nn.functional.cross_entropy(logits, targets, reduction="none").tolist())
            correct += int((logits.argmax(dim=-1) == targets).sum())
            total += len(targets)
    return {"examples": total, "correct": correct, "loss": round(mean(losses), 6)}


def classification_loss(model, inputs, targets, choices):
    return torch.nn.functional.cross_entropy(choice_logits(model, inputs, choices), targets)


def training_progress(steps, total, tokens, elapsed_ms):
    print(f"ROBOT_LORA_PROGRESS steps={steps} total={total} tokens={tokens} elapsed_ms={elapsed_ms}", flush=True)


def train(model, train_rows, batches_for, loss_for, *, epochs, checkpoint_directory, fingerprint, every, resume,
          seed=DEFAULT_SEED, read_rows=None):
    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),
                                  lr=LEARNING_RATE)
    rng = random.Random(seed)
    if resume:
        progress, last_checkpoint = load_checkpoint(checkpoint_directory, fingerprint, model, optimizer, rng,
                                                    length=len(train_rows), batch=BATCH, epochs=epochs)
        print(f"ROBOT_LORA_RESUME step={progress.steps}", flush=True)
    else:
        progress = Progress(1, 0, 0, 0, 0, list(range(len(train_rows))))
        last_checkpoint = None
    resumed_from = progress.steps if resume else None
    carried_ms = progress.elapsed_ms
    total_steps = epochs * ((len(train_rows) + BATCH - 1) // BATCH)
    last_report_ms = carried_ms
    model.train()
    start = monotonic()
    training_progress(progress.steps, total_steps, progress.input_tokens, carried_ms)
    while progress.epoch <= epochs:
        epoch = progress.epoch
        if progress.cursor == 0:
            rng.shuffle(progress.order)
        remaining = progress.order[progress.cursor:]
        rows = read_rows(remaining) if read_rows is not None else (train_rows[index] for index in remaining)
        for inputs, targets in batches_for(rows):
            optimizer.zero_grad(set_to_none=True)
            loss = loss_for(model, inputs, targets)
            loss.backward()
            optimizer.step()
            progress.input_tokens += int(inputs["attention_mask"].sum())
            progress.steps += 1
            progress.cursor += len(targets)
            if progress.cursor == len(train_rows):
                progress.epoch += 1
                progress.cursor = 0
            if every and (progress.steps % every == 0 or progress.epoch > epochs):
                progress.elapsed_ms = carried_ms + round((monotonic() - start) * 1000)
                last_checkpoint = save_checkpoint(checkpoint_directory, fingerprint, progress, model, optimizer, rng)
                print(f"ROBOT_LORA_CHECKPOINT step={progress.steps}", flush=True)
            elapsed_ms = carried_ms + round((monotonic() - start) * 1000)
            if progress.steps < total_steps and elapsed_ms - last_report_ms >= 2000:
                training_progress(progress.steps, total_steps, progress.input_tokens, elapsed_ms)
                last_report_ms = elapsed_ms
        print(f"ROBOT_LORA_EPOCH epoch={epoch} steps={progress.steps} last_loss={loss.item():.6f}", flush=True)
    result = {"elapsed_ms": carried_ms + round((monotonic() - start) * 1000), "steps": progress.steps,
              "input_tokens": progress.input_tokens}
    training_progress(progress.steps, total_steps, progress.input_tokens, result["elapsed_ms"])
    if last_checkpoint is not None:
        result.update(resumed_from_step=resumed_from, checkpoint_every=every,
                      training_state_sha256=sha256(last_checkpoint / "state.safetensors"))
    return result


def run(args):
    print("ROBOT_LORA_STAGE preparation", flush=True)
    started_preparation = monotonic()
    manifest_path = args.payload / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    seed = training_seed(manifest.get("seed", DEFAULT_SEED))
    for name, wanted in manifest["sha256"].items():
        path = args.payload / name
        if sha256(path) != wanted:
            raise ValueError(f"Payload checksum mismatch: {name}")
    threads = len(os.sched_getaffinity(0))
    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    torch.manual_seed(seed)
    model_path = args.payload / "model"
    tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True, padding_side="left")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    epochs = EPOCHS
    corpus_hash = manifest["sha256"]["intents.json"]
    details = {}
    read_rows = None
    if sft_config := manifest.get("objective"):
        if not isinstance(sft_config, dict) or sft_config.get("mode") != "instruction-sft":
            raise ValueError("Unknown offline LoRA objective.")
        if __package__:
            from .sft_objective import InstructionObjective, check_memory, supervised_loss
        else:
            from sft_objective import InstructionObjective, check_memory, supervised_loss
        objective = InstructionObjective(args.payload, tokenizer, sft_config, BATCH)
        estimated_mib = check_memory(model_path, objective)
        hashes = {name: manifest["sha256"][name] for name in ("train.jsonl", "heldout.jsonl")}
        corpus_hash = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
        details = {"objective": "instruction-sft", "split_sha256": hashes, "settings": sft_config,
                   "estimated_memory_mib": estimated_mib, "max_input_tokens": objective.max_input,
                   "max_target_tokens": objective.max_target, "truncated_examples": 0,
                   "preparation_ms": round((monotonic() - started_preparation) * 1000),
                   "preparation_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        train_rows = objective.train_rows
        read_rows = train_rows.rows
        epochs, batches_for, loss_for = objective.epochs, objective.batches, supervised_loss
        assess = objective.evaluate
    else:
        train_rows, heldout_rows = load_corpus(args.payload / "intents.json")
        encoded_classes = [tokenizer.encode(choice, add_special_tokens=False) for choice in CLASSES.values()]
        if any(len(items) != 1 for items in encoded_classes):
            raise ValueError("Every output label must be one token")
        choices = torch.tensor([items[0] for items in encoded_classes])
        batches_for = partial(batches, tokenizer=tokenizer)
        loss_for = partial(classification_loss, choices=choices)
        assess = partial(evaluate, example_batches=list(batches_for(heldout_rows)), choices=choices)
    base = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.float32, local_files_only=True)
    model = get_peft_model(base, LoraConfig(r=8, lora_alpha=16, lora_dropout=0,
                                             target_modules=["q_proj", "v_proj"], task_type="CAUSAL_LM"))
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    if not 0 < trainable < total:
        raise ValueError("Expected the base model to be frozen and the adapter trainable")
    print("ROBOT_LORA_STAGE baseline", flush=True)
    before = assess(model)
    fingerprint = {
        "payload_sha256": sha256(manifest_path), "model_sha256": manifest["sha256"]["model/model.safetensors"],
        "corpus_sha256": corpus_hash, "python_versions": {
            name: version(name) for name in ("torch", "transformers", "peft", "safetensors")
        },
        "seed": seed, "batch": BATCH, "epochs": epochs, "learning_rate": LEARNING_RATE,
        "threads": threads, "dtype": "float32",
    }
    print("ROBOT_LORA_STAGE optimizing", flush=True)
    timings = train(model, train_rows, batches_for, loss_for, epochs=epochs, checkpoint_directory=args.output / "checkpoints",
                    fingerprint=fingerprint, every=args.checkpoint_every, resume=args.resume, seed=seed,
                    read_rows=read_rows)
    print("ROBOT_LORA_STAGE evaluation", flush=True)
    after = assess(model)
    adapter = args.output / "adapter"
    staged = Path(tempfile.mkdtemp(prefix=".adapter-", dir=args.output))
    model.save_pretrained(staged)
    if adapter.exists():
        if sha256(adapter / "adapter_model.safetensors") != sha256(staged / "adapter_model.safetensors"):
            raise ValueError("The saved final adapter differs from the resumed training run.")
    else:
        staged.rename(adapter)
        sync_directory(args.output)
    del model, base
    gc.collect()
    print("ROBOT_LORA_STAGE reload", flush=True)
    fresh_base = AutoModelForCausalLM.from_pretrained(model_path, dtype=torch.float32, local_files_only=True)
    restored = PeftModel.from_pretrained(fresh_base, adapter, local_files_only=True)
    if assess(restored) != after:
        raise RuntimeError("Reloaded adapter differs on the held-out evaluation")
    model_file = model_path / "model.safetensors"
    if sha256(model_file) != manifest["sha256"]["model/model.safetensors"]:
        raise RuntimeError("Base model was modified")
    result = {
        **timings, **details, "seed": seed, "epochs": epochs, "batch": BATCH,
        "threads": threads, "train_examples": len(train_rows),
        "model_revision": manifest["model_revision"], "total_parameters": total,
        "trainable_parameters": trainable, "heldout_before": before, "heldout_after": after,
        "adapter_reloaded": True, "adapter_sha256": sha256(adapter / "adapter_model.safetensors"),
        "model_sha256": manifest["sha256"]["model/model.safetensors"],
        "corpus_sha256": corpus_hash,
        "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.output,
                                     prefix=".result-", delete=False) as target:
        json.dump(result, target, indent=2, allow_nan=False)
        target.write("\n")
        target.flush()
        os.fsync(target.fileno())
        ready = Path(target.name)
    ready.rename(args.output / "result.json")
    sync_directory(args.output)
    print("ROBOT_LORA_RESULT " + json.dumps(result, allow_nan=False), flush=True)
    print("ROBOT_LORA_STAGE complete", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--checkpoint-every", type=int, default=0, help="Keep optimizer checkpoints every N steps")
    parser.add_argument("--resume", action="store_true", help="Resume an existing interrupted output directory")
    args = parser.parse_args()
    if not 0 <= args.checkpoint_every <= 10_000 or args.resume and not args.checkpoint_every:
        parser.error("Use a positive checkpoint interval when resuming.")
    try:
        if args.resume:
            if not args.output.is_dir() or args.output.is_symlink():
                raise ValueError("Select a local interrupted output directory.")
        else:
            args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
        with (args.output / ".training.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if (args.output / "result.json").exists():
                raise ValueError("This training output already has a completed result.")
            run(args)
    except (KeyError, OSError, TypeError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
