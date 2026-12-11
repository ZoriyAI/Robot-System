# Fine-tuning Models in x86-64 VMs Without a GPU

[Русский](CPU-TRAINING.md) · [English documentation](README.md)

The training profile prepares a separate Ubuntu 24.04 VM with a virtual VMDK disk and NoCloud. The QEMU profile uses Minimal and VirtIO. For VMware, a standard Ubuntu with initramfs, a SATA controller, and VMX is provided. RAM, vCPU count, and disk capacity are set independently. During local runs, the host's available RAM is considered with a 2 GiB reserve. In this stage, tests were executed in QEMU/KVM on an Intel Core i5‑13400F.

## Measurements from December 11, 2026

The model is Stories260K FP32, using a static CPU build of llama.cpp 62e9a6c5690a52758c4c0e0ae2512b3f5ddb6d1c, four vCPUs, two epochs, a context and physical batch of 256, and the same synthetic corpus. Time includes the process start, weight loading, calculation, and GGUF saving. RSS refers to the trainer process inside the guest. VM boot time and quality assessment are excluded.

| VM Allocated | Available to Guest, KiB | Time | Peak RSS, MiB | Result |
|---|---:|---:|---:|---|
| 20 GiB | 20 475 116 | 7.922 s | 40.6 | New GGUF saved |
| 30 GiB | 30 797 032 | 8.736 s | 40.8 | New GGUF saved |
| 50 GiB | 51 391 700 | 8.395 s | 40.6 | New GGUF saved |

Input GGUF SHA-256 — `047bf46455a544931cff6fef14d7910154c56afbc23ab1c5e56a72e69912c04b`. Output SHA-256 in all three VMs — `4548d5ea93ddcb65a87c824f272b867ef755708f62814643ddf80a73db9081fc`. Runs were executed sequentially. The trainer required about 41 MiB, so from these three measurements one cannot deduce the advantage of 20 GiB over 30 GiB or predict the speed of larger models. The fact of changed weights being saved was verified. For quality assessment, an independent dataset is needed.

## Reproduction

1. Take [Ubuntu Minimal Cloud Image for Noble amd64](https://cloud-images.ubuntu.com/minimal/releases/noble/release/) and the SHA256SUMS of that release. By default, the bootloader looks for `.images/ubuntu-24.04-minimal-cloudimg-amd64.img`.
2. Build a CPU-only `llama-finetune` from a [fixed llama.cpp revision](https://github.com/ggml-org/llama.cpp/tree/62e9a6c5690a52758c4c0e0ae2512b3f5ddb6d1c/examples/training). The executable must be compatible with the guest's glibc or be statically linked.
3. Download [Stories260K from a fixed revision](https://huggingface.co/ggml-org/tiny-llamas/blob/def3e2dd70df35ecbf6403ea347de4c5977220c1/stories260K.gguf) and verify the SHA-256. The script takes the synthetic corpus from training/corpus.txt.
4. Run the profiles sequentially, changing RAM while keeping the vCPU count unchanged.

~~~bash
cmake -S /path/to/llama.cpp -B /path/to/build \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_STATIC=ON \
  -DGGML_OPENMP=OFF -DGGML_NATIVE=ON -DLLAMA_OPENSSL=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_SERVER=OFF -DCMAKE_EXE_LINKER_FLAGS=-static
cmake --build /path/to/build --target llama-finetune --parallel 4

python3 -B install.py training-vm --ram-gib 20 --vcpus 4 --run \
  --finetune /path/to/build/bin/llama-finetune --model /path/to/stories260K.gguf
~~~

Weights are saved in the guest as `/var/lib/robot-training/trained.gguf`. The file `result.json` on the host contains verifiable hashes and the measurement. `training-result.log` is reading from an allocated VirtIO channel. File `training.vmx` creates profile `--hypervisor vmware`. By default, it takes `noble-server-cloudimg-amd64.img` and its SHA256SUMS from `.images/vmware`. For QEMU, Ubuntu Minimal remains. In that image, a startup initramfs for mounting SATA is absent, so the installer does not accept it for the VMware profile.

## How to Determine the Working Model Size

- **Inference.** To execute queries, weights, KV-cache, and working buffers are needed. GGUF packaging and sufficient RAM allow opening the model. This is a separate test relative to training.
- **Fine-tuning Adapters.** LoRA freezes base weights and updates significantly fewer parameters. A standard backward pass retains its own activation requirements, so a large context and batch still demand memory. [Hugging Face PEFT LoRA](https://huggingface.co/docs/peft/main/conceptual_guides/lora)
- **Updating All Weights.** For simple FP32 AdamW, an approximate lower calculation gives 16 bytes per parameter for weights, gradients, and two optimizer states before accounting for activations, buffers, and the guest OS. The value depends on implementation and format. About 1 billion parameters by this formula requires roughly 14.9 GiB just for the listed structures. [Hugging Face Model Memory Anatomy](https://huggingface.co/docs/transformers/model_memory_anatomy)
- **CPU and Virtualization.** Start with the number of available physical cores as a hypothesis and change one setting at a time. On a larger corpus, measure tokens per second, peak RSS, and an independent quality result. Available CPU instructions, memory bandwidth, and the state of neighboring processes influence speed. [PyTorch CPU threading](https://docs.pytorch.org/docs/2.2/notes/cpu_threading_torchscript_inference.html) · [QEMU system invocation](https://www.qemu.org/docs/master/system/invocation.html)

For comparison with a cloud GPU, rent resources only for a comparable task and use the cost of a completed run of identical quality. Expenses include time, RAM/vCPU or GPU, storage, and possible network traffic. In this stage, cloud execution costs were not measured.

## What the Local Assistant Proposed

Huihui executed three research passes with six searches and three reads. The work yielded links to training memory, CPU threads, and hypervisor parameters. Results were partial. Support for a specific llama.cpp scenario, VM boundaries, and the output on speed were checked separately via source code and guest runs.

## Cloud Launch Economics

For the example, published AWS On-Demand prices in US East (N. Virginia) for Linux, Shared, without pre-installed software were taken. The price list version is 20261210203656, with rates effective from December 1, 2026.

| Resource | vCPU | RAM | Accelerator | Price, USD/h |
|---|---:|---:|---|---:|
| r7i.xlarge | 4 | 32 GiB | CPU | 0.2646 |
| g6.xlarge | 4 | 16 GiB | NVIDIA L4, 24 GB VRAM | 0.8048 |

One hour on r7i.xlarge costs as much as approximately 19 min 44 s on g6.xlarge. To fit within a CPU computational budget at identical quality, the GPU in this example must finish work approximately **3.04 times faster**. Comparison time includes environment loading and result saving. For short Linux launches, EC2 applies a minimum of 60 seconds. Disk, traffic, taxes, and downtime are counted separately. Prices were taken from the catalog; speed was not measured on any cloud instance. [Version of Public AWS CSV](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/20261210203656/us-east-1/index.csv) · [On-Demand Conditions](https://aws.amazon.com/ec2/pricing/on-demand/)

The local ISO is intended for QEMU/VMware. On a standard cloud instance, the same CPU trainer can be run directly in Ubuntu with a prepared model directory and dependencies. Nested KVM and importing VMX into a cloud format are not included in this scenario.

## Fine-tuning LoRA Adapter and Quality Assessment

For Qwen2.5, FP32 is used on CPU. Frozen weights are loaded locally, and a LoRA rank of 8 is applied to q_proj and v_proj. The corpus contains 32 training and 32 separate checking commands of four classes. The classifier chooses one of four labels. The quality metric was measured on the same independent formulations before and after training. The robot's behavior does not cause this check.

Four epochs are fixed, a batch of 4, 4 vCPUs, seed 142, and AdamW with an initial learning rate of 0.0005. Tokens per second are counted by input command tokens, without padding. Peak RSS refers to the trainer process with FP32 loading and assessment. Exact training time includes batch tokenization, the backward pass, and optimizer steps. The first model load, independent assessment, and re-loading of the adapter do not belong to the training time measurement.

Run Python 3.12 in Linux x86-64 and install fixed CPU dependencies into a separate directory. Download files from a fixed model revision. You need config.json, tokenizer.json, tokenizer_config.json, and model.safetensors. The packager bundles them into a read-only ISO and writes hashes to manifest.json. At QEMU check, DHCP remains available to the guest, while routes to the host and the external network are blocked by QEMU restrict=on. [QEMU Behavior](https://www.qemu.org/docs/master/system/invocation.html)

~~~bash
uv pip install --python python3.12 --target /path/to/cpu-packages --only-binary :all: \
  -r training/lora-requirements.txt

python3 -B training/prepare_lora.py \
  --packages /path/to/cpu-packages --model-dir /path/to/qwen-model \
  --revision 060db6499f32faf8b98477b0a26969ef7d8b9987 --output-dir /path/to/new-payload

python3 -B install.py training-vm --ram-gib 20 --vcpus 4 --run \
  --lora-payload /path/to/new-payload/lora-cpu.iso
~~~

[Fixed Qwen2.5‑0.5B Revision](https://huggingface.co/Qwen/Qwen2.5-0.5B/tree/060db6499f32faf8b98477b0a26969ef7d8b9987) · [Fixed Qwen2.5‑1.5B Revision](https://huggingface.co/Qwen/Qwen2.5-1.5B/tree/8faed761d45a263340a0528343f099c05c9a4323) · [PEFT LoRA](https://huggingface.co/docs/peft/main/conceptual_guides/lora)

Alpha runs used the previous set of libraries. Current `training/lora-requirements.txt` is fixed for beta. To reproduce historical strings, take the source and dependencies from the alpha.2 tag.

## Results of 20, 30, and 50 GiB Checks

### LoRA Results

[Summary tables of all measurements](BENCHMARKS.en.md) · [Download CSV](CPU-LORA.csv)

| Qwen2.5 | RAM VM | Training Time | Input Tokens/s | Peak RSS | Accuracy on 32 Held-out Examples | Loss on Held-out Examples |
|---|---:|---:|---:|---:|---:|---:|
| 0.5B | 20 GiB | 49.232 s | 173.1 | 3.34 GiB | 14/32 → 24/32 | 1.5095 → 0.9318 |
| 0.5B | 30 GiB | 57.422 s | 148.4 | 3.28 GiB | 14/32 → 24/32 | 1.5095 → 0.9318 |
| 0.5B | 50 GiB | 44.722 s | 190.5 | 3.26 GiB | 14/32 → 24/32 | 1.5095 → 0.9318 |
| 1.5B | 50 GiB | 147.575 s | 57.7 | 9.19 GiB | 10/32 → 26/32 | 1.3170 → 0.4033 |
| 0.5B · Studio | 20 GiB | 49.668 s | 171.5 | 3.27 GiB | 14/32 → 24/32 | 1.5095 → 0.9318 |
| 0.5B · Studio | 20 GiB | 59.860 s | 142.3 | 3.57 GiB | 14/32 → 24/32 | 1.5095 → 0.9318 |

For alpha runs of Qwen2.5‑0.5B, all five adapters gave identical SHA‑256 and metrics. Each was loaded onto a freshly read base model, after which assessments were repeated. Metrics refer to one synthetic test from four classes. The 20 GiB profile was repeated twice via a browser. For the other configurations, one run was published. The time difference between profiles does not establish a causal influence of RAM size. [Machine-readable receipts and prices](CPU-TRAINING-RESULTS.json)

### Beta Runs on Updated Libraries

Qwen2.5‑0.5B, 20 GiB, 4 vCPUs, 32 steps. The guest recorded 47.155 s, 180.7 input tokens/s, and 3.97 GiB peak RSS. Accuracy rose from 14 to 24 out of 32, and loss from 1.509535 to 0.931820. The saved adapter was reloaded. Library sets and run hashes are indicated in JSON.

### Virtual Disk Compatibility

On a standard Ubuntu image, booting from VMDK via AHCI and reading NoCloud from a SATA carrier passed in QEMU/KVM. Stories260K returned an identical GGUF after 9.497 s of training. This checked the disk scheme. Native VMware Workstation on the machine was not installed, so its launch remains unconfirmed.

### Robot Simulation with Huihui

On an Ubuntu stand, local Huihui chose camera.set_mode. The guest API applied 640×480 and returned the actual value. A movement argument outside the allowed range was rejected. The position of the virtual drive remained 0 m. The API returned 401 without authorization, 404 when the camera was detached, and 409 for an outdated device generation. The check was performed with a virtual camera and drive.

Data for commands was prepared by local Huihui. Duplicates and ambiguous queries were filtered before launch. The tariff calculation was verified independently against the AWS publication. Quality measurements were made on a fixed held-out sample.

## Experimental source path: larger snapshots and lower activation memory

Pending real guest validation, not a released benchmark. The offline packer accepts a Qwen2 snapshot with either `model.safetensors` or `model.safetensors.index.json` plus every indexed shard. The index and shards are checked against the payload manifest before loading and after adapter evaluation. Sharded receipts identify the aggregate as `model_hash_kind=weight_file_manifest_sha256` and include the individual hashes. Single-file receipts retain the historical SHA. [Qwen2.5-7B index](https://huggingface.co/Qwen/Qwen2.5-7B/blob/main/model.safetensors.index.json).

Pass `--microbatch 1` or `--microbatch 2` to `training/prepare_lora.py`; default remains 4. Gradients accumulate across four examples (or the actual final batch count) per optimizer update. FP32 is unchanged. This can reduce activation memory, not the base weight storage; measure RSS, quality and timing rather than claiming a guaranteed saving or speedup. [Gradient accumulation](https://huggingface.co/docs/transformers/grad_accumulation).

For long CPU guest experiments, the CLI accepts e.g. `--run-timeout-seconds 3600`; default LoRA limit remains 720 seconds including boot. Studio still uses the default. This is not checkpoint/resume. Larger models need adequate disk and RAM and real experiments. The four-class corpus remains unchanged; this is not a general SFT trainer.

### RAM guard and activation checkpointing (experimental)

The packer reports a conservative resident FP32 weight floor for unquantized dense Qwen2. Before loading, the trainer compares it with Linux MemTotal/MemAvailable and rejects obviously insufficient RAM. The estimate counts the embedding and transformer projection matrices, excludes biases, norms, the output head, activations, optimizer, LoRA parameters and runtime memory. Passing is not a guarantee against OOM; swap and GPU offload are not part of this path. The actual floor and available RAM are recorded in the receipt.

Opt in to `--activation-checkpointing` in `training/prepare_lora.py` to recompute activations during backward using non-reentrant PyTorch checkpointing. It is off by default and independent of microbatch 1/2/4. Measure quality, peak RSS and runtime against the unchanged FP32 baseline on the same hardware. This does not save training state to disk. [Transformers gradient checkpointing](https://huggingface.co/docs/transformers/grad_checkpointing) · [PyTorch checkpoint](https://docs.pytorch.org/docs/stable/checkpoint.html).
