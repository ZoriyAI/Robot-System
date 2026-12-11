#!/bin/sh
set -eu
source_dir=$1
work_dir=/var/lib/robot-training
install -d -m 0700 "$work_dir" "$work_dir/python"
awk '/^MemTotal:/{print "ROBOT_CPU_RAM_KIB=" $2}' /proc/meminfo
printf '%s\n' 'ROBOT_LORA_PHASE prepare_runtime'
python3 - "$source_dir" "$work_dir/python" <<'PY'
import hashlib
import json
from pathlib import Path
import sys
import tarfile

source, target = map(Path, sys.argv[1:])
archive = source / "python.tar.gz"
with archive.open("rb") as stream:
    actual = hashlib.file_digest(stream, "sha256").hexdigest()
if actual != json.loads((source / "manifest.json").read_text())["sha256"][archive.name]:
    raise ValueError("Dependency archive checksum mismatch")
with tarfile.open(archive, "r:gz") as contents:
    contents.extractall(target, filter="data")
PY
export PYTHONPATH="$work_dir/python"
export PYTHONDONTWRITEBYTECODE=1
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
exec python3 -B "$source_dir/lora_benchmark.py" "$source_dir" "$work_dir/lora"
