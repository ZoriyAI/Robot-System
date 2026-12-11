# CPU training benchmarks

[Русский](BENCHMARKS.md) · [English documentation](README.md)

[Methodology and Reproduction](CPU-TRAINING.en.md) · [CSV for Tables](CPU-LORA.csv) · [Raw JSON Figures](CPU-TRAINING-RESULTS.json) · [Interactive Presentation](https://zoriyai.github.io/Robot-System/#training)

## How to read these numbers

Use the chart for the job you want to improve. **Time to first response** includes processing the request before text appears. **Generation tokens per second** describes new text after that point. **Training input tokens per second** counts how much example text the optimizer processed. Tokens are model-specific text units, so word counts vary with language and tokenizer.

For training, check **held-out accuracy or loss** with the timing. **Peak RSS** is the highest resident memory recorded for the trainer inside the guest. **Guest RAM** is the total you configured for the virtual machine. Compare runs on the same task and hardware before changing RAM, thread count, or model. [Choose your workflow](USER-GUIDE.en.md) · [Inference benchmarks](MODEL-SERVER-DESIGN.md)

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

## Robot X responsiveness

QEMU/KVM, i5-13400F, 1 vCPU, 256 MiB, fixed CPU affinity and tmpfs. Each of the five pairs used the same read-only boot image and an exact copy of the initial state disk.

| Measurement | Median, ms | Min–max, ms |
| --- | ---: | ---: |
| First boot to console | 519.6 | 487.4–520.9 |
| Journal reply on first boot | 126.6 | 92.2–156.9 |
| Reopening the same disk to console | 511.8 | 494.8–517.2 |
| Journal reply after reopening | 124.6 | 90.0–126.0 |

The measurements use the host clock. They cover QEMU startup through the verified console prompt, and the UART round trip for the journal status command. The JSON includes all samples, host load, QEMU version, disk hashes, and firmware hash.

~~~bash
taskset -c 0,1 python3 -B benchmark_robot_x.py --workdir /tmp --output robot-x-response.json
~~~

[Raw results](ROBOT-X-RESPONSE.json)

### Mirrored journal before and after

Robot X now reads both sectors of a mirrored journal record in one VirtIO request. The paired experiment interleaved preview.1 and preview.2 on one QEMU/KVM host, using the same starting state per pair and one read-only boot disk per build. Each version has five trials for each journal. The rows show medians in milliseconds.

| Journal | Operation | preview.1 | preview.2 |
| --- | --- | ---: | ---: |
| Standard | First boot to console | 1366.2 | 1254.3 |
| Standard | First-boot journal reply | 129.0 | 178.3 |
| Standard | Cold reopen to console | 1314.2 | 1340.6 |
| Standard | Journal reply after reopen | 98.5 | 95.2 |
| 96 tasks | First boot to console | 984.7 | 914.5 |
| 96 tasks | First-boot journal reply | 330.6 | 225.1 |
| 96 tasks | Cold reopen to console | 1035.3 | 928.7 |
| 96 tasks | Journal reply after reopen | 361.5 | 300.4 |

Every cold reopen recovered the checklist, session, and memory. On the populated disk, the first journal reply was about 32% shorter. The standard checklist's first reply was slower in this series. The results describe host-observed latency on these two journal sizes. Run the paired check in a quiet interval and review the ranges and host load in its JSON.

~~~bash
git worktree add --detach /tmp/robot-x-preview1 v0.2.0-preview.1
python3 -B benchmark_robot_x.py --baseline /tmp/robot-x-preview1 --workdir /tmp \
  --repetitions 5 --output robot-x-paired.json
~~~

[Full measurements and hashes](ROBOT-X-PAIRED-RESPONSE.json) · [Bilingual charts](https://zoriyai.github.io/Robot-System/#kernel-paired-results)

## CPU projection for instruction fine-tuning

The Qwen2 trainer computes the vocabulary scores at positions with assistant targets. Attention still reads the full prompt. The separate native comparison used Qwen2.5‑0.5B‑Instruct in FP32, four threads on the same i5‑13400F, and four examples padded to 298 tokens. Both methods used the same weights, batch, and loss. Five alternating forward/backward repetitions were timed for each.

| Method | Projected positions per sequence | Median | Min–max |
| --- | ---: | ---: | ---: |
| Full vocabulary projection across the sequence | 298 | 11.421 s | 11.385–11.567 s |
| Projection at assistant target positions | 3 | 8.292 s | 8.254–8.359 s |

The measured batch took about 27% less time. The absolute loss difference was 4.77 × 10⁻⁷. The relative L2 difference across trainable gradients was 1.01 × 10⁻⁵. This comparison covers forward and backward on one long batch. [Projection samples](SFT-PROJECTION-RESULTS.json) · [End-to-end training](SFT-RESULTS.json)

~~~bash
taskset -c 4-7 python3 -B training/benchmark_sft_projection.py /path/to/new-instruction-package/staging \
  --repetitions 5 --output sft-projection.json
~~~

Run with the CPU dependencies used to create the example payload. Preserve the same batch, thread count, CPU affinity, and model when comparing results.

## Release history

For a claim about RAM or hypervisor performance, alternate comparable configurations, run at least five repeats per configuration, and use at least three seeds and 200 independent held-out examples checked for overlap with training. Publish the sample size, median, range, and raw receipts. Native Ubuntu and the VM need the same CPU, model, dataset, and settings.

[Performance by release](https://zoriyai.github.io/Robot-System/#release-performance) · [Release receipt index](RELEASE-PERFORMANCE.json). The published historical points are descriptive observations; later releases with no new run are marked as unmeasured. The updated dependency run is not a controlled version-to-version speedup.
