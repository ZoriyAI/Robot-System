"""Compare Python heap at JSONL validation on the same synthetic text."""
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from itertools import islice
import json
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
from time import perf_counter
import tracemalloc


def measure(loader, train, heldout):
    specification = spec_from_file_location("corpus", loader)
    corpus = module_from_spec(specification)
    specification.loader.exec_module(corpus)
    tracemalloc.start()
    started = perf_counter()
    splits = corpus.read_splits(train, heldout)
    elapsed = round((perf_counter() - started) * 1000)
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    # The same initial rows and counts must survive both validation paths.
    sample = [list(islice(split, 4)) for split in splits]
    return {"rows": [len(split) for split in splits], "peak_python_bytes": peak,
            "retained_python_bytes": retained, "validation_ms_with_tracing": elapsed,
            "sample_sha256": sha256(json.dumps(sample, ensure_ascii=False).encode()).hexdigest()}


def report(baseline, candidate, work):
    work.mkdir()
    splits = (work / "train.jsonl", work / "heldout.jsonl")
    for name, path, count in zip(("train", "heldout"), splits, (10_000, 2_000), strict=True):
        with path.open("x", encoding="utf-8") as stream:
            for index in range(count):
                row = {"instruction": f"{name}-{index:05d} " + "Robot X retains a device journal. " * 15,
                       "response": f"{index % 73} " + "Состояние диска сохранено. " * 10}
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    results = []
    for number in range(1, 6):
        order = ("list", "index") if number % 2 else ("index", "list")
        for profile in order:
            loader = baseline if profile == "list" else candidate
            raw = subprocess.check_output([sys.executable, "-B", str(Path(__file__).resolve()),
                                           "--measure", str(loader), *map(str, splits)],
                                          text=True, timeout=45)
            sample = json.loads(raw)
            assert sample["rows"] == [10_000, 2_000]
            assert not results or results[0]["sample_sha256"] == sample["sample_sha256"]
            results.append({"pair": number, "implementation": profile, **sample})

    metrics = ("peak_python_bytes", "retained_python_bytes", "validation_ms_with_tracing")
    summary = {}
    for implementation in ("list", "index"):
        summary[implementation] = {}
        for metric in metrics:
            values = [row[metric] for row in results if row["implementation"] == implementation]
            summary[implementation][metric] = {"median": median(values), "min": min(values), "max": max(values)}
    return {"scope": "JSONL validation only, CPU, synthetic text, no tokenizer or model. Timings include tracing overhead.",
            "python": platform.python_version(), "total_input_bytes": sum(path.stat().st_size for path in splits),
            "source_hashes": {name: sha256(path.read_bytes()).hexdigest()
                              for name, path in (("list", baseline), ("index", candidate))},
            "runs": results, "summary": summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measure", type=Path, nargs=3, help=argparse.SUPPRESS)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    if args.measure:
        result = measure(*args.measure)
    else:
        if args.baseline is None or args.output_dir is None:
            parser.error("Provide --baseline and a fresh --output-dir.")
        candidate = Path(__file__).resolve().parents[2] / "training" / "sft_corpus.py"
        result = report(args.baseline.resolve(), candidate, args.output_dir.resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
