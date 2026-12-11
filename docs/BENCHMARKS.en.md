# CPU training benchmarks

[Русский](BENCHMARKS.md) · [English documentation](README.md)

[Methodology and Reproduction](CPU-TRAINING.en.md) · [CSV for Tables](CPU-LORA.csv) · [Raw JSON Figures](CPU-TRAINING-RESULTS.json) · [Interactive Presentation](https://zoriyai.github.io/Robot-System/#training)

**Test environment.** Intel Core i5‑13400F, Ubuntu 24.04 x86‑64 in QEMU/KVM, 4 vCPUs, without a GPU. LoRA time covers the training loop. It excludes the Ubuntu boot, initial setup, evaluation, and adapter reload.

## Qwen2.5 · LoRA

Each row is one run (`n = 1`). See the [raw JSON](CPU-TRAINING-RESULTS.json) for configuration, values, and file hashes.

| Model Size and Launch | Guest RAM, GiB | Steps | Input Tokens | Time, s | Input Tokens/s | Peak RSS, GiB | Accuracy Before → After | Loss Before → After |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5B · CLI | 20 | 32 | 8 520 | 49.232 | 173.1 | 3.34 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 0.5B · CLI | 30 | 32 | 8 520 | 57.422 | 148.4 | 3.28 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 0.5B · CLI | 50 | 32 | 8 520 | 44.722 | 190.5 | 3.26 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 1.5B · CLI | 50 | 32 | 8 520 | 147.575 | 57.7 | 9.19 | 10 → 26 out of 32 | 1.316962 → 0.403278 |
| 0.5B · Studio | 20 | 32 | 8 520 | 49.668 | 171.5 | 3.27 | 14 → 24 out of 32 | 1.509535 → 0.931820 |
| 0.5B · Studio | 20 | 32 | 8 520 | 59.860 | 142.3 | 3.57 | 14 → 24 out of 32 | 1.509535 → 0.931820 |

`Studio` denotes a launch from the browser. For repeats, the model, dataset, ISO package, training parameters, metrics, and adapter SHA‑256 matched. Of the three runs on 20 GiB, the median was 49.668 s with a range of 49.232–59.860 s. During the last run, a background Robot X check and local assistant check ran, so its conditions differed. The other rows contain a single run per configuration. The number of test examples was limited to 32 commands of four classes. To measure the influence of RAM or quality portability, additional controlled repeats and an external task set are needed.

The GIF shows a separate 47.156 s run. The cumulative step counter reads 8, 16, 24, and 32 after the four epochs. The score of 24 out of 32 is for held-out commands. [Recording data](DEMONSTRATION-RESULTS.json)

### Beta Control Run

| Model | RAM, GiB | Time, s | Input Tokens/s | Peak RSS, GiB | Accuracy Before → After |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5‑0.5B | 20 | 47.155 | 180.7 | 3.97 | 14 → 24 out of 32 |

Model, dataset, 32 steps, and batch size were the same. The library set changed. The adapter re-loaded, loss stood at 0.931820. This measurement confirms compatibility with the new library set.

## Stories260K · Weight Update

Each configuration was run once (`n = 1`). [Timings and hashes](CPU-TRAINING-RESULTS.json)

| Guest RAM, GiB | Actual Memory, KiB | Time, s | Peak RSS, MiB | Output Check |
| --- | ---: | ---: | ---: | --- |
| 20 | 20 475 116 | 7.922 | 40.6 | New GGUF |
| 30 | 30 797 032 | 8.736 | 40.8 | New GGUF |
| 50 | 51 391 700 | 8.395 | 40.6 | New GGUF |

Four vCPU, two epochs, identical dataset. In all three runs, a single SHA‑256 of the new GGUF was obtained. The test demonstrates a completed weight update cycle. Model quality was not assessed in this experiment.

## Generate your own report

Launch `python3 -B training/benchmark_table.py /path/to/result.json > my-run.csv`. Without an argument, the script exports published runs. Parameters and hashes in JSON allow comparing the launch composition, while the CPU methodology explains what is included in each measurement.

## Release history

For a claim about RAM or hypervisor performance, alternate comparable configurations, run at least five repeats per configuration, and use at least three seeds and 200 independent held-out examples checked for overlap with training. Publish the sample size, median, range, and raw receipts. Native Ubuntu and the VM need the same CPU, model, dataset, and settings.

[Performance by release](https://zoriyai.github.io/Robot-System/#release-performance) · [Release receipt index](RELEASE-PERFORMANCE.json). The published historical points are descriptive observations; later releases with no new run are marked as unmeasured. The updated dependency run is not a controlled version-to-version speedup.
