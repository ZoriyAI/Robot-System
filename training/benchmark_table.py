"""Export the public CPU LoRA benchmark evidence in a spreadsheet-friendly format."""

import argparse
import csv
import json
import re
from statistics import median
from pathlib import Path
import sys

PUBLIC_RESULTS = Path(__file__).resolve().parent.parent / "docs" / "CPU-TRAINING-RESULTS.json"
RELEASE_HISTORY = PUBLIC_RESULTS.with_name("RELEASE-PERFORMANCE.json")


def release_history(history=RELEASE_HISTORY, source=PUBLIC_RESULTS):
    """Summarize new observations without reusing historical receipts as fresh runs."""
    history = json.loads(history.read_text(encoding="utf-8"))
    if history["schema"] != 1:
        raise ValueError("Unsupported release performance schema")
    data = json.loads(source.read_text(encoding="utf-8"))
    runs = {run["receipt_sha256"]: run for run in data["lora"]}
    if len(runs) != len(data["lora"]):
        raise ValueError("Duplicate benchmark receipt")
    tags, used = set(), set()
    output = []
    for entry in history["releases"]:
        tag = entry["tag"]
        if not re.fullmatch(r"v\d+\.\d+\.\d+(?:-(?:alpha|beta|preview|rc)\.\d+)?", tag) or tag in tags:
            raise ValueError("Invalid or duplicate release tag")
        tags.add(tag)
        observations = []
        for receipt in entry["receipts"]:
            if receipt in used:
                raise ValueError("Receipt must not be reused across releases")
            used.add(receipt)
            run = runs[receipt]
            if any(run.get(key) != value for key, value in history["profile"].items()):
                raise ValueError("Release receipt does not match the reference workload")
            if run["result"] != "pass" or run["adapter_reloaded"] is not True:
                raise ValueError("Incomplete training receipt")
            if run["elapsed_ms"] <= 0 or run["peak_rss_kib"] <= 0:
                raise ValueError("Invalid benchmark measurement")
            observations.append(run)
        throughput = [1000 * r["input_tokens"] / r["elapsed_ms"] for r in observations]
        memory = [r["peak_rss_kib"] / 1024**2 for r in observations]
        quality = sorted({f"{r['heldout_after']['correct']}/{r['heldout_after']['examples']}"
                          for r in observations})
        output.append({"tag": tag, "note": entry["note"], "note_ru": entry.get("note_ru", entry["note"]),
                       "published": entry.get("published", True), "samples": len(observations),
                       "tokens_s": median(throughput) if throughput else None,
                       "tokens_s_range": [min(throughput), max(throughput)] if throughput else None,
                       "rss_gib": median(memory) if memory else None,
                       "quality": ", ".join(quality) if quality else None})
    return {"scope": data["scope"], "profile": history["profile"], "releases": output}


FIELDS = (
    "model", "ram_gib", "guest_ram_kib", "vcpus", "steps", "input_tokens", "training_seconds",
    "input_tokens_per_second", "peak_rss_gib", "correct_before", "correct_after", "examples",
    "loss_before", "loss_after", "adapter_reloaded", "dependency_set", "receipt_sha256",
)


def format_run(run):
    before, after = run["heldout_before"], run["heldout_after"]
    seconds = run["elapsed_ms"] / 1000
    model = run.get("model") or f"{run['total_parameters']} parameters ({run['model_revision'][:12]})"
    return (
        model, run["ram_gib"], run["guest_ram_kib"], run["vcpus"], run["steps"],
        run["input_tokens"], f"{seconds:.3f}", f"{run['input_tokens'] / seconds:.1f}",
        f"{run['peak_rss_kib'] / 1024**2:.2f}", before["correct"], after["correct"], after["examples"],
        f"{before['loss']:.6f}", f"{after['loss']:.6f}", str(run["adapter_reloaded"]).lower(),
        run.get("dependency_set", "alpha"),
        run.get("receipt_sha256", ""),
    )


def export(source, stream):
    data = json.loads(source.read_text(encoding="utf-8"))
    runs = data["lora"] if "lora" in data else [data]
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(format_run(run) for run in runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=PUBLIC_RESULTS, help="public results or a local LoRA result.json")
    args = parser.parse_args()
    try:
        export(args.source, sys.stdout)
    except (OSError, ValueError, TypeError, KeyError, ZeroDivisionError) as error:
        parser.exit(2, f"Invalid LoRA result: {error}\n")


if __name__ == "__main__":
    main()
