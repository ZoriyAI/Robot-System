"""Read bounded, local text data for Qwen instruction fine-tuning."""

import json
from pathlib import Path
from unicodedata import normalize


MAX_SPLIT_BYTES = 16 * 1024**2
MAX_LINE_BYTES = 16 * 1024
MAX_TRAIN = 10_000
MAX_HELDOUT = 2_000
DEFAULT_SEED = 142
MAX_SEED = 2**32 - 1


def training_seed(value):
    if type(value) is not int or not 0 <= value <= MAX_SEED:
        raise ValueError("Seed must be an integer from 0 to 4294967295.")
    return value


class CorpusError(ValueError):
    """One problem from the two bounded input datasets, in the active UI languages."""

    def __init__(self, english, russian):
        super().__init__(english)
        self.russian = russian


def normalized_text(value):
    return " ".join(normalize("NFKC", value).casefold().split())


def unique_json_object(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate JSON field")
    return fields


def read_split(path: Path, name, limit, seen):
    label = "обучения" if name == "train" else "проверки"
    if not path.is_file():
        raise CorpusError(f"The {name} split must be a regular JSONL file.",
                          f"Для {label} укажите обычный файл JSONL.")
    if path.stat().st_size > MAX_SPLIT_BYTES:
        raise CorpusError(f"The {name} split exceeds 16 MiB.",
                          f"Файл для {label} превышает 16 МиБ.")
    rows, consumed = [], 0
    with path.open("rb") as stream:
        while line := stream.readline(MAX_LINE_BYTES + 1):
            number = len(rows) + 1
            consumed += len(line)
            if number > limit or consumed > MAX_SPLIT_BYTES:
                raise CorpusError(f"The {name} split exceeds its file or row limit.",
                                  f"Файл для {label} превышает лимит размера или числа строк.")
            if len(line) > MAX_LINE_BYTES:
                raise CorpusError(f"{name} line {number} exceeds 16 KiB.",
                                  f"Строка {number} в файле для {label} превышает 16 КиБ.")
            try:
                record = json.loads(line.decode("utf-8"), object_pairs_hook=unique_json_object)
            except (UnicodeError, ValueError, RecursionError) as error:
                raise CorpusError(f"{name} line {number} must contain one valid UTF-8 JSON object.",
                                  f"В строке {number} файла для {label} нужен один объект JSON в UTF-8.") from error
            if not isinstance(record, dict) or set(record) != {"instruction", "response"} or any(
                not isinstance(value, str) or not value.strip() for value in record.values()
            ):
                raise CorpusError(f"{name} line {number} requires nonempty instruction and response strings.",
                                  f"В строке {number} файла для {label} нужны непустые поля instruction и response.")
            instruction, response = record["instruction"].strip(), record["response"].strip()
            try:
                instruction.encode("utf-8")
                response.encode("utf-8")
            except UnicodeError as error:
                raise CorpusError(f"{name} line {number} contains an invalid Unicode escape.",
                                  f"В строке {number} файла для {label} неверная последовательность Unicode.") from error
            identity = normalized_text(instruction)
            if not identity or identity in seen:
                raise CorpusError(f"Duplicate normalized instruction in {name} at line {number}.",
                                  f"Запрос в строке {number} файла для {label} уже встречается в примерах.")
            seen.add(identity)
            rows.append((instruction, response))
    if not rows:
        raise CorpusError(f"The {name} split is empty.", f"Файл для {label} пуст.")
    return rows


def read_splits(train, heldout):
    seen = set()
    return (read_split(train, "train", MAX_TRAIN, seen), read_split(heldout, "heldout", MAX_HELDOUT, seen))
