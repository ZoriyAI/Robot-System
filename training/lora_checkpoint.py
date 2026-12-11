"""Atomic, tensor-only checkpoints for a local CPU LoRA run."""

from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import random
import re
import tempfile

import torch
from safetensors.torch import load_file, save_file


SCHEMA = "robot-system/cpu-lora-checkpoint/v1"
CHECKPOINT_NAME = re.compile(r"step-(\d{8})")
OPTIMIZER_SLOTS = {"step", "exp_avg", "exp_avg_sq"}


@dataclass
class Progress:
    epoch: int
    cursor: int
    steps: int
    input_tokens: int
    elapsed_ms: int
    order: list[int]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def json_normal(value):
    return json.loads(json.dumps(value, allow_nan=False, sort_keys=True))


def optimizer_contract(optimizer):
    return json_normal(optimizer.state_dict()["param_groups"])


def save_checkpoint(folder, fingerprint, progress, model, optimizer, rng):
    """Publish one immutable step only after the payload and directory are durable."""
    folder.mkdir(mode=0o700, exist_ok=True)
    final = folder / f"step-{progress.steps:08d}"
    if final.exists():
        raise FileExistsError("This training step already has a checkpoint.")
    stage = Path(tempfile.mkdtemp(prefix=".pending-", dir=folder))
    tensors = {"torch_rng": torch.get_rng_state()}
    for name, param in model.named_parameters():
        if param.requires_grad:
            tensors[f"adapter.{name}"] = param.detach().cpu().contiguous().clone()
    optimizer_state = optimizer.state_dict()
    for position, slots in optimizer_state["state"].items():
        if set(slots) != OPTIMIZER_SLOTS:
            raise ValueError("Unexpected AdamW optimizer state.")
        for key, tensor in slots.items():
            tensors[f"optimizer.{position}.{key}"] = tensor.detach().cpu().contiguous().clone()
    tensor_file = stage / "state.safetensors"
    save_file(tensors, str(tensor_file))
    with tensor_file.open("rb") as source:
        os.fsync(source.fileno())
    metadata = {
        "schema": SCHEMA,
        "fingerprint": fingerprint,
        "progress": asdict(progress),
        "optimizer": optimizer_contract(optimizer),
        "python_rng": rng.getstate(),
        "tensors_sha256": digest(tensor_file),
    }
    with (stage / "checkpoint.json").open("x", encoding="utf-8") as target:
        json.dump(metadata, target, separators=(",", ":"), allow_nan=False)
        target.write("\n")
        target.flush()
        os.fsync(target.fileno())
    sync_directory(stage)
    stage.rename(final)
    sync_directory(folder)
    return final


def read_progress(value, length, batch, epochs):
    progress = Progress(**value)
    counts = (progress.cursor, progress.steps, progress.input_tokens, progress.elapsed_ms)
    if any(type(x) is not int or x < 0 for x in counts):
        raise ValueError("Invalid counters in the training checkpoint.")
    if type(progress.epoch) is not int or not 1 <= progress.epoch <= epochs + 1:
        raise ValueError("Invalid epoch in the training checkpoint.")
    if progress.cursor >= length or progress.cursor % batch or progress.epoch > epochs and progress.cursor:
        raise ValueError("Invalid training cursor in the checkpoint.")
    if sorted(progress.order) != list(range(length)) or any(type(x) is not int for x in progress.order):
        raise ValueError("Invalid sample order in the training checkpoint.")
    batches_per_epoch = (length + batch - 1) // batch
    if progress.steps != (progress.epoch - 1) * batches_per_epoch + progress.cursor // batch:
        raise ValueError("The checkpoint step does not match its cursor.")
    return progress


def load_checkpoint(folder, fingerprint, model, optimizer, rng, *, length, batch, epochs):
    """Restore the newest committed step. Incomplete staging directories are ignored."""
    slots = sorted(path for path in folder.glob("step-*") if CHECKPOINT_NAME.fullmatch(path.name))
    if not slots:
        raise ValueError("No committed training checkpoint exists for this run.")
    latest = slots[-1]
    if not latest.is_dir() or latest.is_symlink():
        raise ValueError("Expected a local checkpoint directory.")
    manifest = latest / "checkpoint.json"
    tensor_file = latest / "state.safetensors"
    if any(not path.is_file() or path.is_symlink() for path in (manifest, tensor_file)):
        raise ValueError("A committed training checkpoint is incomplete.")
    if manifest.stat().st_size > 4 * 1024**2:
        raise ValueError("The training checkpoint manifest is too large.")
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    if metadata.get("schema") != SCHEMA or metadata.get("fingerprint") != fingerprint:
        raise ValueError("The checkpoint model, corpus, or training settings do not match.")
    if metadata.get("optimizer") != optimizer_contract(optimizer):
        raise ValueError("The checkpoint optimizer settings do not match.")
    progress = read_progress(metadata["progress"], length, batch, epochs)
    params = {name: param for name, param in model.named_parameters() if param.requires_grad}
    # Two AdamW moments, the trainable tensor itself, and small scalar/RNG/header data.
    limit = 3 * sum(param.numel() * param.element_size() for param in params.values()) + 8 * 1024**2
    if not 0 < tensor_file.stat().st_size <= limit:
        raise ValueError("The training checkpoint tensor size does not match the adapter.")
    if latest.name != f"step-{progress.steps:08d}" or digest(tensor_file) != metadata.get("tensors_sha256"):
        raise ValueError("Checkpoint identity or tensor checksum does not match.")
    tensors = load_file(str(tensor_file), device="cpu")
    torch_rng = tensors.pop("torch_rng")
    expected_state = {}
    parameter_ids = [ident for group in optimizer.state_dict()["param_groups"] for ident in group["params"]]
    for position, (name, param) in zip(parameter_ids, params.items(), strict=True):
        saved = tensors.pop(f"adapter.{name}")
        if saved.shape != param.shape or saved.dtype != param.dtype or not torch.isfinite(saved).all():
            raise ValueError("The adapter checkpoint contains an invalid tensor.")
        with torch.no_grad():
            param.copy_(saved)
        if progress.steps:
            state = {slot: tensors.pop(f"optimizer.{position}.{slot}") for slot in OPTIMIZER_SLOTS}
            for slot in ("exp_avg", "exp_avg_sq"):
                if state[slot].shape != param.shape or state[slot].dtype != param.dtype or not torch.isfinite(state[slot]).all():
                    raise ValueError("The AdamW checkpoint contains an invalid moment.")
            step = state["step"]
            if step.numel() != 1 or step.item() != progress.steps:
                raise ValueError("The AdamW step does not match the training checkpoint.")
            expected_state[position] = state
    if tensors:
        raise ValueError("Unexpected tensors in the training checkpoint.")
    optimizer.load_state_dict({"param_groups": optimizer.state_dict()["param_groups"], "state": expected_state})
    version, random_state, gaussian = metadata["python_rng"]
    rng.setstate((version, tuple(random_state), gaussian))
    torch.set_rng_state(torch_rng)
    return progress, latest
