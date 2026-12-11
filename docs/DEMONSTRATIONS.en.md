# Robot X and CPU LoRA · Working Examples

[Русский](DEMONSTRATIONS.md) · [English documentation](README.en.md)

[Quick Start](QUICKSTART.en.md) · [Studio](STUDIO.en.md) · [Install ISO](ISO.en.md) · [Raw Values of Two Records](DEMONSTRATION-RESULTS.json)

Both GIFs from December 11, 2026, were edited from the output of real QEMU/KVM guests. Pauses are shortened, and local paths are replaced with examples. Checksums and numbers were derived from the corresponding runs.

## Robot X · Preserve Work and Restore It

Click **Start New Session** in [Studio](STUDIO.en.md) or open the guest console with command `python3 -B boot_kernel.py --interactive`. Below is a abridged transcript of the first recording.

~~~text
robot> task-add Verify camera
saved #4
robot> remember Virtual camera checked
saved #5
robot> checkpoint Resume camera checks
saved #6
robot> done 4
saved #7
~~~

Re-open the same disk via Studio or by passing `--state-disk .runs/<run>/state.img`. After a cold boot, the completed item and saved session appear. Command `memory` returned the same note.

~~~text
[x] #4 Verify camera
resume: Resume camera checks
robot> memory
memory: Virtual camera checked
~~~

[Cold Boot and Restoration in GitHub Actions](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml)

## CPU LoRA · Train and Reload an Adapter

Prepare an ISO with Qwen2.5‑0.5B following the [training guide](CPU-TRAINING.en.md). Boot the guest with 20 GiB of RAM and four vCPUs.

~~~bash
python3 -B install.py training-vm --ram-gib 20 --vcpus 4 \
  --run --lora-payload /path/to/lora-cpu.iso
~~~

The recording shows four actual epochs and 32 steps. Training time was **45.958 s**, with a speed of **185.4 input tokens/s**. After loading the saved adapter, accuracy reached **24 out of 32** versus **14 out of 32** before training. Parameters and hashes of this demo are published in JSON. The main series of measurements describes its conditions and repeats separately. [Measurements and Methodology](BENCHMARKS.en.md)
