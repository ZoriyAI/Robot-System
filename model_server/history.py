"""Durable results for the three built-in Model Server workloads."""

from datetime import datetime, timezone
import os
from threading import Lock
from uuid import UUID, uuid4

if __package__:
    from .bench import measurement_number
    from .common import ENGINE_BUILD, atomic_json, model_id, read_json
else:
    from bench import measurement_number
    from common import ENGINE_BUILD, atomic_json, model_id, read_json


CAPACITY = 24
WORKLOADS = {"repeated-json", "registry", "camera-tools", "registry-followup"}
RATES = ("prompt_per_second", "predicted_per_second", "prompt_ms", "predicted_ms", "wall_ms")
COUNTS = ("input_tokens", "output_tokens")


def optional_count(value):
    return value if type(value) is int and value >= 0 else None


def public_measurement(result):
    workload = result["workload"]
    if workload not in WORKLOADS:
        raise ValueError("Unknown measurement workload.")
    raw_settings = result["settings"]
    if not isinstance(raw_settings, dict):
        raise ValueError("Invalid benchmark settings.")
    settings = {"id": model_id(raw_settings["id"])}
    for name in ("context", "threads", "prompt_threads"):
        settings[name] = optional_count(raw_settings.get(name))
    settings["repack"] = raw_settings.get("repack") is True
    requested_repack = raw_settings.get("repack_preference")
    if requested_repack in ("auto", "off"):
        settings["repack_preference"] = requested_repack
    settings["decoding"] = "ngram" if raw_settings.get("decoding") == "ngram" else "standard"
    settings["kv_cache"] = "q8_0" if raw_settings.get("kv_cache") == "q8_0" else "f16"
    row = {
        "workload": workload, "settings": settings, "exact": result["exact"] is True,
        **{name: measurement_number(result.get(name)) for name in RATES},
        **{name: optional_count(result.get(name)) for name in COUNTS},
    }
    basis = result.get("profile_comparison")
    if isinstance(basis, dict):
        build, cpus, version = (basis.get(key) for key in ("build", "vcpus", "fixture_version"))
        if isinstance(build, str) and ENGINE_BUILD.fullmatch(build) and optional_count(cpus) and optional_count(version):
            row["profile_comparison"] = {"build": build, "vcpus": cpus, "fixture_version": version}
    if workload == "registry-followup":
        row.update({
            "first_visible_ms": measurement_number(result.get("first_visible_ms")),
            "cold_first_visible_ms": measurement_number(result.get("cold_first_visible_ms")),
            "cold_wall_ms": measurement_number(result.get("cold_wall_ms")),
            "cold_exact": result["cold_exact"] is True,
            "cached_prompt_tokens": optional_count(result.get("cached_prompt_tokens")),
        })
    if workload == "camera-tools":
        checks = result["checks"]
        if not isinstance(checks, dict):
            raise ValueError("Invalid measurement checks.")
        row["checks"] = {key: checks[key] if type(checks[key]) is bool else None
                         for key in ("read", "update")}
    return row


class History:
    def __init__(self, path):
        self.path = path
        self.lock = Lock()

    def read(self):
        try:
            if self.path.stat().st_size > 128 * 1024:
                raise ValueError("Benchmark history is too large.")
            report = read_json(self.path)
        except FileNotFoundError:
            return []
        if not isinstance(report, dict) or report.get("schema_version") != 1:
            raise ValueError("Unrecognized benchmark history format.")
        records = report["records"]
        if not isinstance(records, list) or len(records) > CAPACITY:
            raise ValueError("Invalid benchmark history records.")
        safe = []
        for row in records:
            recorded = datetime.fromisoformat(row["recorded_at"])
            if recorded.tzinfo is None:
                raise ValueError("Benchmark history timestamp must include a time zone.")
            safe.append({"id": str(UUID(row["id"])), "recorded_at": recorded.astimezone(timezone.utc).isoformat(),
                         **public_measurement(row)})
        return safe

    def recent(self):
        with self.lock:
            return self.read()

    def append(self, result):
        row = {"id": str(uuid4()), "recorded_at": datetime.now(timezone.utc).isoformat(),
               **public_measurement(result)}
        with self.lock:
            saved = {"schema_version": 1, "records": [row, *self.read()[:CAPACITY - 1]]}
            atomic_json(self.path, saved)
            directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        return row
