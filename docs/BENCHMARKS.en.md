# CPU training benchmarks

[Русский](BENCHMARKS.md) · [English documentation](README.md)

[Methodology and Reproduction](CPU-TRAINING.en.md) · [CSV for Tables](CPU-LORA.csv) · [Raw JSON Figures](CPU-TRAINING-RESULTS.json) · [Interactive Presentation](https://zoriyai.github.io/Robot-System/#training)

**Test environment.** Intel Core i5‑13400F, Ubuntu 24.04 x86‑64 in QEMU/KVM, 4 vCPUs, without a GPU. LoRA time covers the training loop. It excludes the Ubuntu boot, initial setup, evaluation, and adapter reload.

## Qwen2.5 · LoRA

| Model Size and Launch | Guest RAM, GiB | Steps | Input Tokens | Time, s | Input Tokens/s | Peak RSS, GiB | Accuracy Before → After | Loss Before → After |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5B · CLI | 20 | 32 | 8 520 | 49.232 | 173.1 | 3.34 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 0.5B · CLI | 30 | 32 | 8 520 | 57.422 | 148.4 | 3.28 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 0.5B · CLI | 50 | 32 | 8 520 | 44.722 | 190.5 | 3.26 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 1.5B · CLI | 50 | 32 | 8 520 | 147.575 | 57.7 | 9.19 | 10 → 26 out of 32 | 1.316962 → 0.403278 |
| 0.5B · Studio | 20 | 32 | 8 520 | 49.668 | 171.5 | 3.27 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 0.5B · Studio | 20 | 32 | 8 520 | 59.860 | 142.3 | 3.57 | 14 → 24 out of 32 | 1.509535 → 0.931820 |

`Studio` denotes a launch from the browser. For repeats, the model, dataset, ISO package, training parameters, metrics, and adapter SHA‑256 matched. Of the three runs on 20 GiB, the median was 49.668 s with a range of 49.232–59.860 s. During the last run, a background Robot X check and local assistant check ran, so its conditions differed. The other rows contain a single run per configuration. The number of test examples was limited to 32 commands of four classes. To measure the influence of RAM or quality portability, additional controlled repeats and an external task set are needed.

The GIF shows a separate 45.958 s run in the [recording receipt](DEMONSTRATION-RESULTS.json). The step counter is cumulative. It reads 8, 16, 24, and 32 at the ends of the four epochs. The score of 24 out of 32 refers to held-out commands.

### Beta Control Run

| Model | RAM, GiB | Time, s | Input Tokens/s | Peak RSS, GiB | Accuracy Before → After |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5‑0.5B | 20 | 47.155 | 180.7 | 3.97 | 14 → 24 out of 32 |

Model, dataset, 32 steps, and batch size were the same. The library set changed. The adapter re-loaded, loss stood at 0.931820. This measurement confirms compatibility with the new library set.

## Stories260K · Weight Update

| Guest RAM, GiB | Actual Memory, KiB | Time, s | Peak RSS, MiB | Output Check |
| --- | ---: | ---: | ---: | --- |
| 20 | 20 475 116 | 7.922 | 40.6 | New GGUF |
| 30 | 30 797 032 | 8.736 | 40.8 | New GGUF |
| 50 | 51 391 700 | 8.395 | 40.6 | New GGUF |

Four vCPU, two epochs, identical dataset. In all three runs, a single SHA‑256 of the new GGUF was obtained. The test demonstrates a completed weight update cycle. Model quality was not assessed in this experiment.

## Generate your own report

Launch `python3 -B training/benchmark_table.py /path/to/result.json > my-run.csv`. Without an argument, the script exports published runs. Parameters and hashes in JSON allow comparing the launch composition, while the CPU methodology explains what is included in each measurement.

## Release history

[Performance by release](https://zoriyai.github.io/Robot-System/#release-performance) · [Release receipt index](RELEASE-PERFORMANCE.json). The published historical points are descriptive observations; later releases with no new run are marked as unmeasured. The updated dependency run is not a controlled version-to-version speedup.

## Matched CPU comparison (development tool)

Use `python3 -B training/benchmark_table.py --compare local-series.json > comparison.json` for a controlled two-variant experiment. This is separate from the historical release graph and preserves the existing CSV command. The tool does not run training or automatically approve a release.

Use the existing `{"scope": "...", "lora": [...]}` receipt collection. Preserve chronological order as baseline/candidate, candidate/baseline, and repeat. For each attempt keep its unique receipt SHA-256, variant (`baseline` or `candidate`), seed, actual workload and result (`pass` or `fail`; failed attempts need planned configuration but no fabricated metrics). Add the exact `source_commit`, `microbatch`, `activation_checkpointing`, `dtype`, `dependency_set` (exact lock identity), and `environment_sha256` (digest of a retained, sanitized host/OS/affinity/VM allocation/background-load protocol). Record these fields explicitly for both variants; do not backfill historical records from assumptions. Keep the original receipt files and environment record for review. The scope must not contain personal paths or secrets.

The tool rejects reused receipts, changed configuration, unmatched models/corpora/environments, inconsistent work and invalid measurements. It reports failures and median/min/max per arm plus paired candidate-minus-baseline differences for throughput, peak trainer RSS, training time, held-out accuracy and loss. Only complete successful pairs enter statistics. At least five successful pairs, three matched seeds and 200 held-out examples, with no failed attempts, are minimum evidence checks, not proof of improved performance or independent data. The current fixed-seed trainer needs a separate validated seed/corpus extension before all checks can pass. Review actual run order, corpus overlap, noise, end-to-end time and quality; use a separate series for native vs guest or different RAM, not this same-environment comparison. No new measurements are included in this change.

Required common fields: `environment_sha256`, `model_revision`, `model_sha256`, `corpus_sha256`, `ram_gib`, `vcpus`, `threads`, `batch`, `epochs`, `train_examples`, `hypervisor`, `gpu_passthrough` (false), `dependency_set`, `dtype`. A passing attempt must also include positive integer `elapsed_ms`, `input_tokens`, `peak_rss_kib`, `steps`, `adapter_reloaded` (true), and `heldout_after` (`examples`, `correct`, `loss`). All digest strings use lowercase hexadecimal; `source_commit` is the 40-character Git SHA. The report checks metadata consistency, not cryptographic provenance of the retained files. The current command is for matched same-environment variants; #22 still requires separate native-versus-guest and RAM-profile experiments and review.
