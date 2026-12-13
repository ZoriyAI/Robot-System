"""Populate the immutable public FastEmbed cache before starting private memory."""

from hashlib import file_digest
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from huggingface_hub import snapshot_download


REPOSITORY = "Qdrant/bge-small-en-v1.5-onnx-Q"
REVISION = "aa8f8b060edb00e03bfdd08813a2949946c8ba55"
WEIGHTS = "model_optimized.onnx"
WEIGHTS_SHA256 = "51f1bd0addd6e859e42c2c8021a5e5461385bb676a649f4b269aa445449f2431"
FILES = (WEIGHTS, "config.json", "ort_config.json", "special_tokens_map.json",
         "tokenizer.json", "tokenizer_config.json", "vocab.txt")
CACHE = Path("/cache/hub")


def seed():
    data = CACHE / ("models--" + REPOSITORY.replace("/", "--"))
    snapshot = data / "snapshots" / REVISION
    if not all((snapshot / name).is_file() for name in FILES):
        snapshot_download(REPOSITORY, revision=REVISION, cache_dir=CACHE, token=False,
                          allow_patterns=list(FILES), max_workers=2)
    with (snapshot / WEIGHTS).open("rb") as model:
        if file_digest(model, "sha256").hexdigest() != WEIGHTS_SHA256:
            raise ValueError("The verified embedding archive does not match its published SHA-256.")
    ref = data / "refs" / "main"
    if ref.is_file() and ref.read_text(encoding="ascii").strip() == REVISION:
        return
    ref.parent.mkdir(mode=0o700, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="ascii", dir=ref.parent, prefix="seed-", delete=False) as pointer:
        pointer.write(REVISION)
        pointer.flush()
        os.fsync(pointer.fileno())
    os.replace(pointer.name, ref)


if __name__ == "__main__":
    seed()
