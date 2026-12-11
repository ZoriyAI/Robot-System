# Robot-System · Viewfinder

**A small x86‑64 robot OS and a reproducible lab for fine-tuning language models on CPUs.**

[Русский](README.ru.md) · [Live demo](https://zoriyai.github.io/Robot-System/) · [Quick start](docs/QUICKSTART.md) · [Handbook](docs/README.md) · [Benchmarks](docs/BENCHMARKS.md) · [Discussions](https://github.com/ZoriyAI/Robot-System/discussions)

![Viewfinder boot presentation with its cyan optical mark on a dark interface](docs/assets/robot-system.png)

[![Source checks](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml/badge.svg?branch=main)](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml) [![License: noncommercial](https://img.shields.io/badge/license-noncommercial-165955)](LICENSE)

## What you can run

| Profile | What it demonstrates |
| --- | --- |
| **Robot X** | A UEFI-booted kernel with a ring‑3 console. Add a checklist item or note, shut the VM down, and recover it from the same VirtIO state disk. |
| **Training VM** | An Ubuntu-based CPU-only LoRA lab. Choose RAM and vCPUs, fine-tune Qwen2.5 with a fixed dataset, then reload the adapter and compare held-out accuracy. |
| **Robot simulation** | A separate Ubuntu guest with a local-model bridge. The model selected a new virtual camera resolution, the API returned the applied value, and an out-of-bounds movement request was rejected. |

Robot-System is an **Linux/QEMU beta**. The custom kernel, simulation, and training VM are three separate execution environments. Hardware robot support and a native VMware Workstation run are pending.

## Start with Viewfinder Studio

[Download the Linux x86-64 release](https://github.com/ZoriyAI/Robot-System/releases/tag/v0.2.0-beta.1), extract it and run `./start-studio.sh`. In the local browser, build the [Robot X UEFI ISO](docs/ISO.md), install it into virtual disks, or configure a CPU training VM. In the Robot X workspace, use the checklist, notes, and session recovery from the guest disk.

[![Viewfinder Studio with a live Robot X checklist, notes, and recovery](docs/assets/studio-workspace.png)](docs/STUDIO.md)

[Studio instructions](docs/STUDIO.md) · [Download the ISO](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-beta.1/Robot-X-x86_64.iso) · [Join the discussion](https://github.com/ZoriyAI/Robot-System/discussions)

## Run Robot X from the terminal

Use a Linux x86‑64 host with GCC, GNU binutils, QEMU/KVM and OVMF. The smoke test needs access to /dev/kvm. [Full prerequisites and expected output](docs/QUICKSTART.md)

~~~bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
python3 -B boot_kernel.py
~~~

The smoke test starts two guests and reads the same state disk back after a cold boot. For the interactive console use python3 -B boot_kernel.py --interactive. For Qwen LoRA, see [the guest setup and offline payload guide](docs/CPU-TRAINING.md).

## CPU-only benchmark

Four vCPUs, 32 training steps, 32 held-out intent examples. Timings cover training, while memory shows peak trainer RSS inside the guest. [Full numeric tables](docs/BENCHMARKS.md) · [CSV](docs/CPU-LORA.csv) · [JSON](docs/CPU-TRAINING-RESULTS.json)

| Model | VM RAM | Training time | Peak RSS | Held-out correct |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5‑0.5B | 20 GiB | 49.232 s | 3.34 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B | 30 GiB | 57.422 s | 3.28 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B | 50 GiB | 44.722 s | 3.26 GiB | 14 → 24 / 32 |
| Qwen2.5‑1.5B | 50 GiB | 147.575 s | 9.19 GiB | 10 → 26 / 32 |
| Qwen2.5‑0.5B (Studio repeats) | 20 GiB | 49.668–59.860 s | 3.27–3.57 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B (beta dependencies) | 20 GiB | 47.155 s | 3.97 GiB | 14 → 24 / 32 |

Results are for this held-out task. The five alpha 0.5B runs saved identical adapters. The 20 GiB profile was repeated from Studio. Other configurations have one recorded run each.

## Explore or contribute

[Changelog](CHANGELOG.md) · [Release process](docs/RELEASING.md) · [External tasks and MCP](docs/ROBOT-AGENTS.md)

- [Start here](docs/README.md) for installation, architecture, the command reference, and laboratory guides.
- [Roadmap](docs/ROADMAP.md) for verified capabilities and open research. [Audit and first contributions](docs/PUBLIC-ROADMAP.md) lists prioritized gaps and ways to reproduce a run.
- [Issues](https://github.com/ZoriyAI/Robot-System/issues) for reproducible findings and feature proposals. [Contributing](CONTRIBUTING.md) explains how to attach guest evidence.
- If the experiments are useful to you, star the repository to follow the next release.

Project maintainer [ZoriyAI](https://github.com/ZoriyAI). The source is available under the [Robot-System Noncommercial Source License](LICENSE). Commercial and internal business use requires prior written permission. [Third-party notices](NOTICE.md)
