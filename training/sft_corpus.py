"""Read bounded, local text data for Qwen instruction fine-tuning."""

import json
from pathlib import Path
from unicodedata import normalize


MAX_SPLIT_BYTES = 16 * 1024**2
MAX_LINE_BYTES = 16 * 1024
MAX_TRAIN = 10_000
MAX_HELDOUT = 2_000


def normalized_text(value):
    return " ".join(normalize("NFKC", value).casefold().split())


def unique_json_object(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def read_split(path: Path, name, limit, seen):
    if not path.is_file():
        raise ValueError(f"The {name} split must be a regular JSONL file.")
    if path.stat().st_size > MAX_SPLIT_BYTES:
        raise ValueError(f"The {name} split exceeds 16 MiB.")
    rows, consumed = [], 0
    with path.open("rb") as stream:
        while line := stream.readline(MAX_LINE_BYTES + 1):
            number = len(rows) + 1
            consumed += len(line)
            if number > limit or consumed > MAX_SPLIT_BYTES:
                raise ValueError(f"The {name} split exceeds its file or row limit.")
            if len(line) > MAX_LINE_BYTES:
                raise ValueError(f"{name} line {number} exceeds 16 KiB.")
            try:
                record = json.loads(line.decode("utf-8"), object_pairs_hook=unique_json_object)
            except (UnicodeError, ValueError, RecursionError) as error:
                raise ValueError(f"{name} line {number} must contain one valid UTF-8 JSON object.") from error
            if not isinstance(record, dict) or set(record) != {"instruction", "response"} or any(
                not isinstance(value, str) or not value.strip() for value in record.values()
            ):
                raise ValueError(f"{name} line {number} requires nonempty instruction and response strings.")
            instruction, response = record["instruction"].strip(), record["response"].strip()
            try:
                instruction.encode("utf-8")
                response.encode("utf-8")
            except UnicodeError as error:
                raise ValueError(f"{name} line {number} contains an invalid Unicode escape.") from error
            identity = normalized_text(instruction)
            if not identity or identity in seen:
                raise ValueError(f"Duplicate normalized instruction in {name} at line {number}.")
            seen.add(identity)
            rows.append((instruction, response))
    if not rows:
        raise ValueError(f"The {name} split is empty.")
    return rows


def read_splits(train, heldout):
    seen = set()
    return (read_split(train, "train", MAX_TRAIN, seen), read_split(heldout, "heldout", MAX_HELDOUT, seen))
