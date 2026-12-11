"""Read bounded, local text data for Qwen instruction fine-tuning."""

from array import array
from hashlib import sha256
import json
import os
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


def text_fingerprint(value):
    return sha256(normalized_text(value).encode("utf-8")).digest()


def decode_row(line, name, label, number):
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
    return instruction, response


def file_identity(stream):
    stat = os.fstat(stream.fileno())
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def check_identity(stream, expected, name, label):
    if file_identity(stream) != expected:
        raise CorpusError(f"The {name} split changed during training preparation or reading. Check it again.",
                          f"Файл для {label} изменился во время подготовки или чтения. Проверьте его заново.")


class IndexedSplit:
    """Keep row offsets while reading text from the same JSONL file on demand."""

    def __init__(self, path, name, label, offsets, identity):
        self.path = path
        self.name = name
        self.label = label
        self.offsets = offsets
        self.identity = identity

    def __len__(self):
        return len(self.offsets)

    def __iter__(self):
        return self.rows(range(len(self)))

    def rows(self, order):
        with self.path.open("rb") as stream:
            check_identity(stream, self.identity, self.name, self.label)
            for index in order:
                stream.seek(self.offsets[index])
                yield decode_row(stream.readline(MAX_LINE_BYTES + 1), self.name, self.label, index + 1)
            check_identity(stream, self.identity, self.name, self.label)


def read_split(path: Path, name, limit, seen):
    label = "обучения" if name == "train" else "проверки"
    if not path.is_file():
        raise CorpusError(f"The {name} split must be a regular JSONL file.",
                          f"Для {label} укажите обычный файл JSONL.")
    offsets, consumed = array("Q"), 0
    with path.open("rb") as stream:
        identity = file_identity(stream)
        if identity[2] > MAX_SPLIT_BYTES:
            raise CorpusError(f"The {name} split exceeds 16 MiB.",
                              f"Файл для {label} превышает 16 МиБ.")
        while line := stream.readline(MAX_LINE_BYTES + 1):
            number = len(offsets) + 1
            if number > limit or consumed + len(line) > MAX_SPLIT_BYTES:
                raise CorpusError(f"The {name} split exceeds its file or row limit.",
                                  f"Файл для {label} превышает лимит размера или числа строк.")
            instruction, _ = decode_row(line, name, label, number)
            fingerprint = text_fingerprint(instruction)
            if fingerprint in seen:
                raise CorpusError(f"Duplicate normalized instruction in {name} at line {number}.",
                                  f"Запрос в строке {number} файла для {label} уже встречается в примерах.")
            seen.add(fingerprint)
            offsets.append(consumed)
            consumed += len(line)
        check_identity(stream, identity, name, label)
    if not offsets:
        raise CorpusError(f"The {name} split is empty.", f"Файл для {label} пуст.")
    return IndexedSplit(path, name, label, offsets, identity)


def read_splits(train, heldout):
    seen = set()
    return (read_split(train, "train", MAX_TRAIN, seen), read_split(heldout, "heldout", MAX_HELDOUT, seen))
