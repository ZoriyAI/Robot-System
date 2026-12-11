"""Export the public CPU LoRA benchmark evidence in a spreadsheet-friendly format."""

import argparse
import csv
import json
from pathlib import Path
import sys

PUBLIC_RESULTS = Path(__file__).resolve().parent.parent / "docs" / "CPU-TRAINING-RESULTS.json"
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
