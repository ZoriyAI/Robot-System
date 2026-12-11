"""Assistant-response training for the offline Qwen2 workload."""

from collections import Counter
from itertools import batched, islice
import json
from math import prod
from pathlib import Path
import re

import torch

if __package__:
    from .sft_corpus import normalized_text, read_splits, text_fingerprint
else:
    from sft_corpus import normalized_text, read_splits, text_fingerprint


IGNORE = -100
GENERATION_SAMPLES = 16
GENERATION_BATCH = 4
CHAT_END = "<|im_end|>"


class InstructionObjective:
    def __init__(self, payload, tokenizer, config, batch):
        self.train_rows, self.heldout_rows = read_splits(payload / "train.jsonl", payload / "heldout.jsonl")
        self.tokenizer = tokenizer
        self.batch = batch
        self.max_length = config["max_sequence_length"]
        self.epochs = config["epochs"]
        self.stop = tokenizer.convert_tokens_to_ids(CHAT_END)
        self.pad = tokenizer.pad_token_id
        self.max_target = 0
        self.max_input = 0
        if CHAT_END not in tokenizer.all_special_tokens or not tokenizer.chat_template or self.pad is None:
            raise ValueError("A Qwen2 chatbot tokenizer with an end-of-message token is required.")
        if type(self.max_length) is not int or not 32 <= self.max_length <= 512:
            raise ValueError("Choose an SFT sequence length from 32 to 512.")
        if type(self.epochs) is not int or not 1 <= self.epochs <= 10:
            raise ValueError("Choose one to ten SFT epochs.")
        targets = Counter()
        for name, split in (("train", self.train_rows), ("heldout", self.heldout_rows)):
            for index, row in enumerate(split, start=1):
                try:
                    prompt, answer = self.encode(row)
                    self.max_input = max(self.max_input, len(prompt) + len(answer))
                    self.max_target = max(self.max_target, len(answer))
                    if name == "train":
                        targets[text_fingerprint(row[1])] += 1
                except ValueError as error:
                    raise ValueError(f"{name} line {index}: {error}") from error
        self.common_answer = targets.most_common(1)[0][0]

    def encode(self, row):
        instruction, response = row
        if any(token in field for token in self.tokenizer.all_special_tokens for field in row):
            raise ValueError("contains a reserved chat control token.")
        user = [{"role": "user", "content": instruction}]
        prompt = self.tokenizer.apply_chat_template(user, tokenize=True, add_generation_prompt=True)
        full = self.tokenizer.apply_chat_template(user + [{"role": "assistant", "content": response}], tokenize=True)
        if not prompt or full[:len(prompt)] != prompt or self.stop not in full[len(prompt):]:
            raise ValueError("the tokenizer's assistant boundary is unsupported.")
        answer = full[len(prompt):full.index(self.stop, len(prompt)) + 1]
        if len(answer) < 2:
            raise ValueError("the answer has no content tokens.")
        if len(prompt) + len(answer) > self.max_length:
            raise ValueError("prompt and response exceed the selected sequence length.")
        return prompt, answer

    def batches(self, rows):
        for group in batched(rows, self.batch):
            yield collate([self.encode(row) for row in group], self.pad)

    def decode_batch(self, model, prompts, limits, width):
        left = [width - len(prompt) for prompt in prompts]
        ids = torch.tensor([[self.pad] * padding + prompt for prompt, padding in zip(prompts, left, strict=True)])
        masks = torch.tensor([[0] * padding + [1] * len(prompt)
                              for prompt, padding in zip(prompts, left, strict=True)])
        output = model.generate(input_ids=ids, attention_mask=masks, do_sample=False,
                                eos_token_id=self.stop, pad_token_id=self.pad, max_new_tokens=max(limits))
        for sequence, limit in zip(output, limits, strict=True):
            yield self.tokenizer.decode(sequence[width:width + limit], skip_special_tokens=True)

    def generated_answers(self, model, rows, batch_size):
        for group in batched(rows, batch_size):
            prompts, targets = zip(*(self.encode(row) for row in group), strict=True)
            limits = [min(self.max_length - len(prompt), len(target) + 8)
                      for prompt, target in zip(prompts, targets, strict=True)]
            width = max(map(len, prompts))
            if width + max(limits) <= self.max_length:
                yield from self.decode_batch(model, prompts, limits, width)
            else:
                # Do not use a larger padded context than the user's budget.
                for prompt, limit in zip(prompts, limits, strict=True):
                    yield from self.decode_batch(model, [prompt], [limit], len(prompt))

    def evaluate(self, model):
        model.eval()
        loss_sum, tokens, correct, exact = 0., 0, 0, 0
        check_rows = list(islice(self.heldout_rows, GENERATION_SAMPLES))
        baseline = sum(text_fingerprint(response) == self.common_answer for _, response in check_rows)
        with torch.inference_mode():
            for inputs, labels in self.batches(self.heldout_rows):
                scores, targets = supervised_scores(model, inputs, labels)
                loss_sum += torch.nn.functional.cross_entropy(scores, targets, reduction="sum").item()
                correct += int((scores.argmax(dim=-1) == targets).sum())
                tokens += targets.numel()
            generated = self.generated_answers(model, check_rows, min(self.batch, GENERATION_BATCH))
            for row, text in zip(check_rows, generated, strict=True):
                exact += normalized_text(text) == normalized_text(row[1])
        return {"examples": len(self.heldout_rows), "target_tokens": tokens, "loss": round(loss_sum / tokens, 6),
                "correct_tokens": correct, "generation_examples": len(check_rows), "generation_exact": exact,
                "most_common_baseline_exact": baseline}


def collate(examples, pad):
    width = max(len(prompt) + len(answer) for prompt, answer in examples)
    input_ids, attention_mask, labels = [], [], []
    for prompt, answer in examples:
        padding = width - len(prompt) - len(answer)
        input_ids.append(prompt + answer + [pad] * padding)
        attention_mask.append([1] * (len(prompt) + len(answer)) + [0] * padding)
        labels.append([IGNORE] * len(prompt) + answer + [IGNORE] * padding)
    return {"input_ids": torch.tensor(input_ids), "attention_mask": torch.tensor(attention_mask)}, torch.tensor(labels)


def supervised_scores(model, inputs, labels):
    shifted = labels[:, 1:]
    positions = shifted.ne(IGNORE).any(dim=0).nonzero(as_tuple=True)[0]
    expected = shifted[:, positions]
    scored = expected.ne(IGNORE)
    logits = model(**inputs, use_cache=False, logits_to_keep=positions).logits
    return logits[scored], expected[scored]


def supervised_loss(model, inputs, labels):
    scores, targets = supervised_scores(model, inputs, labels)
    return torch.nn.functional.cross_entropy(scores, targets)


def check_memory(model_path, objective):
    """Estimate a CPU FP32 working set before loading weights in the guest."""
    weights = model_path / "model.safetensors"
    with weights.open("rb") as stream:
        header_size = int.from_bytes(stream.read(8), "little")
        if not 1 <= header_size <= 4 * 1024**2:
            raise ValueError("Unsupported Qwen2 safetensors header size.")
        header = json.loads(stream.read(header_size))
    params = sum(prod(tensor["shape"]) for name, tensor in header.items() if name != "__metadata__")
    config = json.loads((model_path / "config.json").read_text())
    # FP32 weights and load/reload work space, forward activations, and projected logits.
    weights_bytes = params * 4 * 2
    activations = objective.batch * objective.max_input * config["hidden_size"] * config["num_hidden_layers"] * 4 * 8
    logits = objective.batch * objective.max_input * config["vocab_size"] * 4 * 2
    required = (1024**3 + weights_bytes + activations + logits + 1024**2 - 1) // 1024**2
    available = re.search(r"^MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text(), re.M)
    if available is None or int(available[1]) // 1024 < required:
        raise ValueError(f"This SFT job estimates a need for {required} MiB of available memory before loading weights.")
    return required
