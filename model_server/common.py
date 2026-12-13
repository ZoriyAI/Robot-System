"""Shared Model Server constants and on-disk JSON contracts."""

import json
import os
from pathlib import Path
import re
import uuid

HERE = Path(__file__).resolve().parent
DATA = Path("/var/lib/robot-model-server")
GIB = 1024**3
CHUNK = 1024**2
INFERENCE_TIMEOUT = 420
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,55}")
DIGEST = re.compile(r"[a-f0-9]{64}")
ENGINE_BUILD = re.compile(r"b[0-9]+-[a-f0-9]{12}")


class Conflict(ValueError):
    pass


def atomic_json(path, value):
    temp = path.with_name(f".{path.name}-{uuid.uuid4().hex}")
    with temp.open("x", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False)
        output.flush()
        os.fsync(output.fileno())
    temp.replace(path)


def read_json(path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def model_id(value):
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise ValueError("Use a model ID with letters a–z, numbers or hyphens.")
    return value
