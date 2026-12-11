"""Audit a local Robot-System intent adapter against a fixed bilingual corpus."""
import argparse
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata

HERE = Path(__file__).resolve().parent
LANGUAGES = ("en", "ru")
PER_CLASS = 25
CORPUS_LIMIT_BYTES = 256 * 1024
NEAR_MATCH_RATIO = .84


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.findall(r"\w+", text))


def load_examples(corpus, reference):
    if any(not path.is_file() or path.stat().st_size > CORPUS_LIMIT_BYTES for path in (corpus, reference)):
        raise ValueError("Choose a reference and an audit file of at most 256 KiB each.")
    source = json.loads(reference.read_text(encoding="utf-8"))
    train, heldout = (source[name] for name in ("train", "heldout"))
    labels = tuple(train)
    if len(labels) != 4 or set(labels) != set(heldout):
        raise ValueError("The reference corpus must define the same four intents in both splits.")
    reference_texts = {normalized(text) for split in (train, heldout) for rows in split.values() for text in rows}
    used = reference_texts.copy()
    expected = {(language, label): PER_CLASS for language in LANGUAGES for label in labels}
    counts = Counter()
    examples = []
    for number, line in enumerate(corpus.read_text(encoding="utf-8").splitlines(), start=1):
        row = json.loads(line)
        if not isinstance(row, dict) or set(row) != {"language", "intent", "text"}:
            raise ValueError(f"Evaluation line {number} must contain language, intent and text.")
        language, label, text = (row[key] for key in ("language", "intent", "text"))
        if not all(isinstance(value, str) for value in (language, label, text)):
            raise ValueError(f"Evaluation line {number} must contain text values.")
        group = (language, label)
        clean = normalized(text)
        if group not in expected or not clean or len(text) > 512:
            raise ValueError(f"Evaluation line {number} contains an unsupported language, intent or length.")
        if clean in used:
            raise ValueError(f"Evaluation line {number} duplicates an existing or evaluation request.")
        if len(clean.split()) >= 5:
            matcher = SequenceMatcher(a=clean, autojunk=False)
            for original in reference_texts:
                if min(len(clean), len(original)) / max(len(clean), len(original)) < NEAR_MATCH_RATIO:
                    continue
                matcher.set_seq2(original)
                if matcher.quick_ratio() >= NEAR_MATCH_RATIO and matcher.ratio() >= NEAR_MATCH_RATIO:
                    raise ValueError(f"Evaluation line {number} is too close to an existing request. Review the wording.")
        used.add(clean)
        counts[group] += 1
        examples.append((language, label, text))
    if counts != expected:
        raise ValueError("Provide 25 requests per intent in each of the two languages.")
    return examples


def score(model, tokenizer, examples):
    if __package__:
        from .lora_benchmark import BATCH, CLASSES, PROMPT, choice_logits
    else:
        from lora_benchmark import BATCH, CLASSES, PROMPT, choice_logits
    import torch

    labels = tuple(CLASSES)
    encoded = [tokenizer.encode(token, add_special_tokens=False) for token in CLASSES.values()]
    if any(len(choice) != 1 for choice in encoded):
        raise ValueError("The tokenizer must represent all four answer labels as single tokens.")
    choices = torch.tensor([choice[0] for choice in encoded])
    label_index = {label: index for index, label in enumerate(labels)}
    loss_sum = 0.0
    summaries = {lang: {"correct": 0, "total": 0, "confusion": {actual: {predicted: 0 for predicted in labels}
                                                              for actual in labels}} for lang in LANGUAGES}
    model.eval()
    with torch.inference_mode():
        for start in range(0, len(examples), BATCH):
            chunk = examples[start:start + BATCH]
            inputs = tokenizer([PROMPT.format(text=text) for _, _, text in chunk],
                               padding=True, return_tensors="pt")
            logits = choice_logits(model, inputs, choices)
            targets = torch.tensor([label_index[label] for _, label, _ in chunk])
            loss_sum += torch.nn.functional.cross_entropy(logits, targets, reduction="sum").item()
            predicted = logits.argmax(dim=-1).tolist()
            for (language, target, _), answer in zip(chunk, predicted, strict=True):
                result = summaries[language]
                chosen = labels[answer]
                result["confusion"][target][chosen] += 1
                result["correct"] += int(chosen == target)
                result["total"] += 1
    return {"correct": sum(row["correct"] for row in summaries.values()),
            "total": len(examples), "loss": round(loss_sum / len(examples), 6), "languages": summaries}


def run(args):
    examples = load_examples(args.data, args.reference)
    result = {"schema": 1, "examples": len(examples), "examples_per_language_and_intent": PER_CLASS,
              "corpus_sha256": sha256(args.data.read_bytes()).hexdigest(),
              "reference_sha256": sha256(args.reference.read_bytes()).hexdigest(),
              "leakage_check": "Normalized duplicates plus a lexical near-match threshold against both existing splits.",
              "near_match_ratio": NEAR_MATCH_RATIO}
    if args.validate:
        return result

    from peft import PeftModel
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)
    tokenizer = AutoTokenizer.from_pretrained(args.model_dir, local_files_only=True, padding_side="left")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(args.model_dir, local_files_only=True, use_safetensors=True,
                                               dtype=torch.float32)
    result["base"] = score(model, tokenizer, examples)
    result["threads"] = args.threads
    if args.adapter:
        if not (args.adapter / "adapter_model.safetensors").is_file():
            raise ValueError("Choose a local adapter directory with adapter_model.safetensors.")
        tuned = PeftModel.from_pretrained(model, args.adapter, local_files_only=True)
        result["adapter"] = score(tuned, tokenizer, examples)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=HERE / "intent_evaluation.jsonl")
    parser.add_argument("--reference", type=Path, default=HERE / "intents.json")
    parser.add_argument("--validate", action="store_true", help="Check input balance and leakage without loading a model")
    parser.add_argument("--model-dir", type=Path, help="Local directory with Qwen2 weights and tokenizer")
    parser.add_argument("--adapter", type=Path, help="Compare with a local classification adapter")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.validate and args.model_dir is None:
        parser.error("Provide --model-dir to score a model or use --validate to check the corpus.")
    if args.threads < 1:
        parser.error("Choose at least one CPU thread.")
    result = json.dumps(run(args), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
