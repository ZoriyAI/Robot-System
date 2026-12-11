# Robot-System · Viewfinder

**A small x86‑64 robot OS and a reproducible lab for fine-tuning language models on CPUs.**

[Русский](README.ru.md) · [Live demo](https://zoriyai.github.io/Robot-System/) · [Quick start](docs/QUICKSTART.md) · [Wiki](https://github.com/ZoriyAI/Robot-System/wiki) · [Benchmarks](docs/CPU-TRAINING.md)

![Viewfinder boot presentation with its cyan optical mark on a dark interface](docs/assets/robot-system.png)

[![Source checks](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml/badge.svg?branch=main)](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml) [![License: noncommercial](https://img.shields.io/badge/license-noncommercial-165955)](LICENSE)

## What you can run

| Profile | What it demonstrates |
| --- | --- |
| **Robot X** | A UEFI-booted kernel with a ring‑3 console. Add a checklist item or note, shut the VM down, and recover it from the same VirtIO state disk. |
| **Training VM** | An Ubuntu-based CPU-only LoRA lab. Choose RAM and vCPUs, fine-tune Qwen2.5 with a fixed dataset, then reload the adapter and compare held-out accuracy. |
| **Robot simulation** | A separate Ubuntu guest with a local-model bridge. The model selected a new virtual camera resolution, the API returned the applied value, and an out-of-bounds movement request was rejected. |

Robot-System is an **engineering preview**. The custom kernel, simulation, and training VM are three separate execution environments. Hardware robot support and a native VMware Workstation run are pending.

## Run Robot X

Use a Linux x86‑64 host with GCC, GNU binutils, QEMU/KVM and OVMF. The smoke test needs access to /dev/kvm. [Full prerequisites and expected output](docs/QUICKSTART.md)

~~~bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
python3 -B boot_kernel.py
~~~

The smoke test starts two guests and reads the same state disk back after a cold boot. For the interactive console use python3 -B boot_kernel.py --interactive. For Qwen LoRA, see [the guest setup and offline payload guide](docs/CPU-TRAINING.md).

## CPU-only benchmark

Four vCPUs, 32 training steps, 32 held-out intent examples. Timings cover training, while memory shows peak trainer RSS inside the guest. [Protocol and exact receipts](docs/CPU-TRAINING.md) · [JSON](docs/CPU-TRAINING-RESULTS.json)

| Model | VM RAM | Training time | Peak RSS | Held-out correct |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5‑0.5B | 20 GiB | 49.232 s | 3.34 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B | 30 GiB | 57.422 s | 3.28 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B | 50 GiB | 44.722 s | 3.26 GiB | 14 → 24 / 32 |
| Qwen2.5‑1.5B | 50 GiB | 147.575 s | 9.19 GiB | 10 → 26 / 32 |

Results are for this held-out task. All three 0.5B runs saved identical adapters. There is one measured run per configuration.

## Explore or contribute

- [Start here](docs/README.md) for installation, architecture, the command reference, and laboratory guides.
- [Roadmap](docs/ROADMAP.md) for verified capabilities and open research.
- [Issues](https://github.com/ZoriyAI/Robot-System/issues) for reproducible findings and feature proposals. [Contributing](CONTRIBUTING.md) explains how to attach guest evidence.
- If the experiments are useful to you, star the repository to follow the next release.

Project maintainer [ZoriyAI](https://github.com/ZoriyAI). The source is available under the [Robot-System Noncommercial Source License](LICENSE). Commercial and internal business use requires prior written permission. [Third-party notices](NOTICE.md)
