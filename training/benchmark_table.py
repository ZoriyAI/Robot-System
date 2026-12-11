"""Export the public CPU LoRA benchmark evidence in a spreadsheet-friendly format."""

import argparse
import csv
import json
import math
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



# The comparison manifest is an ordered local collection of existing LoRA
# receipts with explicit experiment metadata. It is not the release index.
MATCH_FIELDS = (
    "environment_sha256", "model_revision", "model_sha256", "corpus_sha256",
    "ram_gib", "vcpus", "threads", "batch", "epochs", "train_examples",
    "hypervisor", "gpu_passthrough", "dependency_set", "dtype",
)
VARIANT_FIELDS = ("source_commit", "microbatch", "activation_checkpointing")


def positive_int(value):
    return type(value) is int and value > 0


def measured_metrics(run):
    if not all(positive_int(run[key]) for key in
               ("elapsed_ms", "input_tokens", "peak_rss_kib", "steps")):
        raise ValueError("Non-positive or non-integer measurement")
    if run["adapter_reloaded"] is not True:
        raise ValueError("Successful receipt requires adapter reload")
    heldout = run["heldout_after"]
    examples, correct, loss = heldout["examples"], heldout["correct"], heldout["loss"]
    if (not positive_int(examples) or type(correct) is not int or not 0 <= correct <= examples
            or type(loss) not in (float, int) or not math.isfinite(loss) or loss < 0):
        raise ValueError("Invalid held-out result")
    return {"tokens_s": 1000 * run["input_tokens"] / run["elapsed_ms"],
            "rss_gib": run["peak_rss_kib"] / 1024**2,
            "training_seconds": run["elapsed_ms"] / 1000,
            "accuracy": correct / examples, "loss": loss}


def ranges(values):
    return {"median": median(values), "min": min(values), "max": max(values)} if values else None


def compare_series(data):
    """Summarize AB/BA pairs; never infer a release speedup from this report."""
    runs = data["lora"]
    if not isinstance(runs, list) or not runs or len(runs) % 2:
        raise ValueError("Supply complete, ordered baseline/candidate pairs")
    if not isinstance(data["scope"], str) or not data["scope"].strip():
        raise ValueError("Record the anonymized experiment scope")
    seen, seeds, settings, pairs = set(), set(), {}, []
    reference = None
    workload = None
    for offset in range(0, len(runs), 2):
        expected = ("baseline", "candidate") if (offset // 2) % 2 == 0 else ("candidate", "baseline")
        pair = runs[offset:offset + 2]
        if tuple(r["variant"] for r in pair) != expected:
            raise ValueError("Pairs must alternate AB then BA in actual execution order")
        if (any(type(run["seed"]) is not int or run["seed"] < 0 for run in pair)
                or pair[0]["seed"] != pair[1]["seed"]):
            raise ValueError("Each pair must use the same integer seed")
        seeds.add(pair[0]["seed"])
        metrics, status = {}, {}
        for run in pair:
            for key in ("receipt_sha256", "environment_sha256", "model_sha256", "corpus_sha256"):
                if not isinstance(run[key], str) or not re.fullmatch(r"[0-9a-f]{64}", run[key]):
                    raise ValueError(f"Invalid {key}")
            receipt = run["receipt_sha256"]
            if receipt in seen:
                raise ValueError("Duplicate receipt")
            seen.add(receipt)
            profile = {key: run[key] for key in MATCH_FIELDS}
            if any(not isinstance(run[key], str) or not run[key].strip()
                   for key in ("model_revision", "hypervisor", "dependency_set", "dtype")):
                raise ValueError("Missing or invalid matched workload metadata")
            if any(not positive_int(run[key]) for key in
                   ("ram_gib", "vcpus", "threads", "batch", "epochs", "train_examples")):
                raise ValueError("Invalid workload configuration")
            if run["gpu_passthrough"] is not False:
                raise ValueError("Only CPU-only receipts belong in this comparison")
            if reference is None:
                reference = profile
            if profile != reference:
                raise ValueError("Unmatched workload or environment")
            variant = run["variant"]
            variant_config = {key: run[key] for key in VARIANT_FIELDS}
            if (not isinstance(run["source_commit"], str)
                    or not re.fullmatch(r"[0-9a-f]{40}", run["source_commit"])
                    or not positive_int(run["microbatch"])
                    or run["microbatch"] > run["batch"]
                    or type(run["activation_checkpointing"]) is not bool):
                raise ValueError("Invalid variant configuration")
            if variant_config != settings.setdefault(variant, variant_config):
                raise ValueError("Variant settings changed within the series")
            status[variant] = run["result"]
            if run["result"] == "pass":
                metrics[variant] = measured_metrics(run)
                actual_workload = (run["steps"], run["input_tokens"], run["heldout_after"]["examples"])
                if workload is None:
                    workload = actual_workload
                if actual_workload != workload:
                    raise ValueError("Measured work or held-out size changed")
            elif run["result"] != "fail":
                raise ValueError("Record every attempt as pass or fail")
        pairs.append({"seed": pair[0]["seed"], "order": list(expected),
                      "receipts": [r["receipt_sha256"] for r in pair],
                      "status": status, "metrics": metrics})
    if settings["baseline"] == settings["candidate"]:
        raise ValueError("Baseline and candidate configurations are identical")
    complete = [p for p in pairs if len(p["metrics"]) == 2]
    blockers = []
    if len(complete) < 5:
        blockers.append("Fewer than five successful matched pairs")
    if len({p["seed"] for p in complete}) < 3:
        blockers.append("Fewer than three successful matched seeds")
    if workload is None or workload[2] < 200:
        blockers.append("Fewer than 200 held-out examples")
    if len(complete) != len(pairs):
        blockers.append("One or more attempts failed; investigate before promotion")
    names = ("tokens_s", "rss_gib", "training_seconds", "accuracy", "loss")
    summary = {side: {key: ranges([p["metrics"][side][key] for p in complete])
                      for key in names} for side in ("baseline", "candidate")}
    deltas = {key: ranges([p["metrics"]["candidate"][key] - p["metrics"]["baseline"][key]
                          for p in complete]) for key in names}
    return {"scope": data["scope"], "profile": reference, "variants": settings,
            "pairs": pairs, "successful_pairs": len(complete), "attempted_pairs": len(pairs),
            "seeds": sorted(seeds), "summary": summary, "candidate_minus_baseline": deltas,
            "review_blockers": blockers, "minimum_evidence_complete": not blockers,
            "note": "Descriptive paired statistics only; inspect raw receipts, run order, background load, "
                    "quality and variability before any release claim."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=PUBLIC_RESULTS, help="public results or a local LoRA result.json")
    parser.add_argument("--compare", action="store_true", help="summarize an ordered local matched series as JSON")
    args = parser.parse_args()
    try:
        if args.compare:
            report = compare_series(json.loads(args.source.read_text(encoding="utf-8")))
            print(json.dumps(report, indent=2, allow_nan=False))
        else:
            export(args.source, sys.stdout)
    except (OSError, ValueError, TypeError, KeyError, ZeroDivisionError) as error:
        parser.exit(2, f"Invalid LoRA result: {error}\n")


if __name__ == "__main__":
    main()
