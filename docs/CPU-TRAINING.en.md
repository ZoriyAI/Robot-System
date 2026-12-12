# Fine-tuning Models in x86-64 VMs Without a GPU

[Русский](CPU-TRAINING.md) · [English documentation](README.md)

The pinned Qwen2.5-0.5B Training VM adapter can be checked and exported to one GGUF for Model Server. [Export guide and tested example](ADAPTER-EXPORT.en.md)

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

1. Take [Ubuntu Minimal Cloud Image for Noble amd64](https://cloud-images.ubuntu.com/minimal/releases/noble/release/) and both `SHA256SUMS` and `SHA256SUMS.gpg` from that release. By default, the bootloader looks for `.images/ubuntu-24.04-minimal-cloudimg-amd64.img`.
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

Weights are saved in the guest as `/var/lib/robot-training/trained.gguf`. The file `result.json` on the host contains verifiable hashes and the measurement. `training-result.log` is reading from an allocated VirtIO channel. File `training.vmx` creates profile `--hypervisor vmware`. By default, it takes `noble-server-cloudimg-amd64.img` and its signed checksum list from `.images/vmware`. For QEMU, Ubuntu Minimal remains. In that image, a startup initramfs for mounting SATA is absent, so the installer does not accept it for the VMware profile.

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
uv pip install --python python3.12 --target /path/to/cpu-packages --require-hashes --only-binary :all: \
  -r training/lora-requirements.txt

python3 -B training/prepare_lora.py \
  --packages /path/to/cpu-packages --model-dir /path/to/qwen-model \
  --revision 060db6499f32faf8b98477b0a26969ef7d8b9987 --output-dir /path/to/new-payload

python3 -B install.py training-vm --ram-gib 20 --vcpus 4 --run \
  --lora-payload /path/to/new-payload/lora-cpu.iso
~~~

[Fixed Qwen2.5‑0.5B Revision](https://huggingface.co/Qwen/Qwen2.5-0.5B/tree/060db6499f32faf8b98477b0a26969ef7d8b9987) · [Fixed Qwen2.5‑1.5B Revision](https://huggingface.co/Qwen/Qwen2.5-1.5B/tree/8faed761d45a263340a0528343f099c05c9a4323) · [PEFT LoRA](https://huggingface.co/docs/peft/main/conceptual_guides/lora)

Alpha runs used the previous set of libraries. Current `training/lora-requirements.txt` is fixed for beta. To reproduce historical strings, take the source and dependencies from the alpha.2 tag.

### Follow the optimizer in Studio

Choose **Start training after setup** in the CPU fine-tuning form. In **Latest run**, watch Studio check the package, evaluate the base model, train the adapter, evaluate the held-out examples, and reload the saved adapter. The step count comes from the Ubuntu guest process.

The input rate counts tokens without padding over the completed optimizer time, including checkpoint writes. The baseline evaluation and adapter reload have their own stages. Save **Download run results** when the job is complete.

The 20 GiB QEMU/KVM check with four vCPUs processed 5,544 input tokens in 29.162 seconds over 24 steps, about 190.1 input tokens/s. The starting model matched 3 of 12 held-out targets and the reloaded adapter matched 10. A separate job was stopped after saving step 8. **Continue CPU training** reopened the same disk, restored the progress count and produced an adapter with the same SHA‑256. [Actual Studio replay](assets/studio-training-live.en.gif) · [Run and resume receipt](STUDIO-TRAINING-LIVE-RESULTS.json)

### Estimate how long training has left

Use **Compare measured CPU training examples** before launching. The example table gives the model, RAM and observed conditions so you can decide whether the comparison fits your workload.

While the optimizer runs, Studio uses the latest two to five completed timing intervals after the first warm-up interval. It multiplies the fastest and slowest observed rates of time per step by the number of remaining steps. A resumed VM collects a new sample. The display waits for fresh data after a long silence and switches to the evaluation stage once optimization finishes. The range describes optimizer time under recent conditions. Evaluation and adapter reload have separate stages.

The uninterrupted and resumed runs used an isolated 20 GiB QEMU/KVM guest with four vCPUs and a pinned Qwen2.5‑0.5B‑Instruct example. See the receipt for the actual remaining time and where the estimate missed. [Measurements and method](TRAINING-ETA-RESULTS.json) · [Phone capture](assets/training-eta.en.png)

| Observed optimizer sample | On-screen range | Actual time left |
| --- | ---: | ---: |
| Uninterrupted, step 4 of 24 | 27–58 s | 61.214 s |
| Uninterrupted, step 22 | 2–4 s | 3.722 s |
| Resumed at 8, measured at 12 | 15–27 s | 15.684 s |
| Resumed, step 22 | 2–3 s | 3.079 s |

The range covered 6 of 10 browser samples for the uninterrupted run and 5 of 6 for the resumed run. A later slowdown widened the range in the uninterrupted run. The examples show how to interpret the estimate on one workload.

### Read the held-out evaluation time

Training VM generates answers in groups of up to four. It keeps each example's output limit and uses individual requests when padding would exceed the chosen sequence length. In a 32 GiB QEMU/KVM guest with four vCPUs, four paired repeats per phase produced identical texts. Median answer-generation evaluation went from **4.68 to 3.08 s** before training and **3.24 to 1.99 s** after training. The optimizer has its own separate timing in the report.

A fresh 20 GiB Training VM booted the updated offline ISO, ran 24 optimizer steps with Qwen2.5‑0.5B‑Instruct, reloaded the new adapter and repeated the same evaluation. Exact held-out answers increased from 3 to 10 out of 12. Results depend on the model, length of the answers and your data. [Paired and full ISO receipts](SFT-BATCHED-EVAL-RESULTS.json)

## Resume interrupted CPU LoRA training

Build the offline ISO with `training/prepare_lora.py` from this release. In Viewfinder Studio, go to **Setup → CPU fine-tuning**, choose QEMU/KVM, enter the ISO path, and turn on **Start training after setup**. Under **Training recovery**, enter an optimizer-step interval such as `4`. Use **Cancel job** to interrupt the run. The job log shows the last committed step. When **Continue CPU training** appears, select that run and start it again. Studio opens its original VM disk.

From the terminal, save the `VM artifacts` directory printed by the first command and pass it to `--resume` after the job stops.

~~~bash
python3 -B install.py training-vm --ram-gib 20 --vcpus 4 --run \
  --lora-payload /path/to/new-payload/lora-cpu.iso --checkpoint-every 4

python3 -B install.py training-vm --resume .runs/training-REPLACE-WITH-YOUR-RUN-ID
~~~

Keep `training.vmdk`, `cpu.iso`, `seed.iso`, and `profile.json` together. A checkpoint stores the trainable adapter, AdamW state, random number generators, and shuffled sample order. It is published after a completed optimizer step, so interruptions can cost up to the work since the last completed save. Each saved step uses disk space. A new run with interval `0` follows the original benchmark path. The guest does not fine-tune on an ordinary boot. Resume uses the exact saved payload and refuses incompatible settings, a completed run, or damaged checkpoint tensors.

Qwen2.5‑0.5B was interrupted after step 8 and resumed to step 32 in an Ubuntu guest with 20 GiB and 4 vCPUs. The final adapter and optimizer/RNG tensors matched an uninterrupted run byte for byte. Both held-out evaluations reached 24/32. [Cold restart results](LORA-RECOVERY-RESULTS.json)

## Fine-tune on your own instructions and answers

### Build the training ISO in Studio

Open **Setup → Build a LoRA package from your JSONL**. Choose two distinct JSONL files in the browser, or expand **Enter local paths instead**. Files must be nonempty and at most 16 MiB each. The picker copies them into the local project. Then enter the CPU package directory, a local Qwen2 snapshot and its exact revision. The package folder contains the pinned CPython 3.12 x86-64 dependencies prepared above. Use a dedicated folder for those dependencies.

1. Keep one record per line, with two nonempty strings named `instruction` and `response`. Keep held-out prompts out of the training split. A small independent set helps you check whether the adapter learned more than the most common answer.
2. Keep the default **256 tokens per example** and **4 passes** for a first attempt with short examples. Click **Build training ISO**. Studio reports the file and line if a JSONL entry is malformed or an instruction repeats across the splits. The exact token count is checked again by the tokenizer in the guest.
3. In **CPU fine-tuning**, select **Use the latest package built here**. Choose the guest RAM and vCPUs, enable **Start training after setup** and set a checkpoint interval if you need recovery. Then select **Prepare training VM**.
4. Download the run results. Compare exact held-out answers and loss before and after training. Keep the ISO and the Training VM directory if you want to reproduce or resume it.

The ISO contains your private examples and is saved under the local project run directory. Training runs inside the guest with those files. In the documented run, Studio built and reopened a package with 24 training and 12 held-out records. Qwen2.5‑0.5B‑Instruct reached 10/12 exact held-out answers, up from 3/12 after 24 optimizer steps (30.479 s). [Live Studio and guest results](TRAINING-STUDIO-PACKAGER-RESULTS.json)


Use this workflow when you have examples of requests and the answers you want a model to produce. The tested base is Qwen2.5‑0.5B‑Instruct with a Qwen2 chat template. This is instruction fine-tuning with a LoRA adapter. The original model file stays intact. Prompts and padding are masked in the loss. The assistant answer and its end token are supervised.

1. Create two UTF‑8 JSONL files. Each line contains `instruction` and `response` as nonempty strings. Training uses one file. Evaluation reads the separate held-out file. Keep the held-out instructions out of training. The packager compares normalized instructions across both files to catch exact duplication.
2. Download the compatible Qwen snapshot and prepare pinned CPU packages using the preceding section. For the public worked example, use [Qwen2.5‑0.5B‑Instruct at revision 7ae5576](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct/tree/7ae557604adf67be50417f59c2c2f167def9a775) and the example files below.
3. Build the offline ISO, then select it in **Setup → CPU fine-tuning** or use the CLI. The ISO contains a copy of the text files. Keep it alongside your training data. Leave checkpointing off or set a positive interval to make the guest resumable.

~~~json
{"instruction":"Reply with one category. Request: Read the current frame size.","response":"camera"}
~~~

~~~bash
python3 -B training/prepare_lora.py \
  --packages /path/to/cpu-packages --model-dir /path/to/qwen-instruct \
  --revision 7ae557604adf67be50417f59c2c2f167def9a775 \
  --train-jsonl training/examples/route-train.jsonl \
  --eval-jsonl training/examples/route-heldout.jsonl \
  --max-sequence-length 96 --sft-epochs 4 --output-dir /path/to/new-instruction-package

python3 -B install.py training-vm --ram-gib 20 --vcpus 4 --run \
  --lora-payload /path/to/new-instruction-package/lora-cpu.iso --checkpoint-every 4
~~~

The current limits are 16 MiB per split, 16 KiB per line, 10,000 training examples, 2,000 held-out examples, 32–512 tokens per example, and 1–10 epochs. The guest refuses overlong sequences before loading weights. It does not silently shorten an answer. It checks available memory and tokenizes one batch at a time. The receipt records the model revision, both split hashes, effective settings, and peak memory. Use a smaller model, a shorter sequence limit with matching examples, or more guest RAM if the run does not fit.

### How JSONL is read during training

Training VM checks each split and builds a small index of row positions. It then reads just the selected rows for each batch. The seed determines the shuffle. When you continue from a checkpoint, the saved order and cursor select the next rows. The guest checks the exact length of prompts and answers before loading the weights. Shorten the example or increase the selected sequence limit if the guest reports an overlong row.

The comparison script runs JSONL validation in fresh Python processes on 10,000 training and 2,000 held-out synthetic examples. Python traced peak allocations of 21.2 MiB with the earlier loader and 1.5 MiB with the indexed loader, using five alternating pairs. This measures the validation step. Training also allocates memory for the model, optimizer and activations.

~~~bash
lab=$(mktemp -d)
git show v0.2.0-preview.30:training/sft_corpus.py > "$lab/previous-loader.py"
python3 -B docs/experiments/cpu-sft-corpus-memory.py --baseline "$lab/previous-loader.py" --output-dir "$lab/inputs"
~~~

[Exact results and ranges](SFT-CORPUS-MEMORY-RESULTS.json)

The indexed trainer also completed a fresh 24-step run from a sealed offline ISO on an Ubuntu KVM guest configured with 20 GiB and four vCPUs. The native run used the same four physical CPU threads and guest-equivalent memory cap. After reloading, the two adapters matched each other and the earlier run byte for byte. Exact answers went from 3 to 10 of 12 on the existing test. The report gives the ISO, weight and split hashes, and both environments. [Actual indexed training](SFT-INDEXED-TRAINING-RESULTS.json)

The sample routes requests to a camera, a drive, or a journal. It has 24 training and 12 held-out examples. The frozen model produced **3/12** exact answers. The most-common-answer baseline produced **4/12**. After 24 optimizer steps and reloading the adapter, exact answers rose to **10/12** and held-out loss fell from **2.239372 to 0.320297**. Greedy exact accuracy evaluates up to the first 16 held-out records. The token-weighted loss covers the entire held-out split. Native CPU and Ubuntu QEMU/KVM returned identical final tensors. [Training and recovery receipts](SFT-RESULTS.json)

## Reproduce training and check 200 requests

In **Prepare the CPU training package**, enter a **Training seed** between `0` and `4294967295`. The CLI equivalent is `--seed 317` on `training/prepare_lora.py`. Keep the same seed, model revision, data and CPU settings when comparing repeated runs. The package report and the training result record the seed. Resume checks the stored payload and seed. Packages made before this field use `142`.

We built a new offline ISO with seed `317` and booted it with 20 GiB and four KVM vCPUs. The guest reported the same seed, completed 32 optimizer steps, and reloaded the adapter. On the original 32-example test, base and adapter scored 14 and 29. Packaging rejected `-1` before creating the output. [ISO and guest verification](CPU-TRAINING-SEED-RESULTS.json)

Check the built-in, four-choice intent adapter on a separate set of 200 sample requests. English and Russian each contain 25 requests per intent, including status, diagnostics, stopping and checkpointing. Run these commands from the source directory. The second command requires the locked CPU training dependencies and the exact base model used for the adapter.

```bash
python3 -B training/intent_audit.py --validate
python3 -B training/intent_audit.py --threads 4 \
  --model-dir /path/to/base-model --adapter /path/to/adapter --output intent-audit.json
```

Read `base` and `adapter` in the report. Compare `correct` out of `total`, four-choice cross-entropy (`loss`), and the confusion counts under `languages`. The validation detects identical normalized requests and flags close lexical matches against both original splits at `0.84` for requests of five or more normalized words. The prompts are synthetic. Use your own untouched review set as well when judging a real workload or a free-form instruction-tuned adapter.

In a 32 GiB QEMU/KVM VM with four vCPUs, we ran a separate comparison on Qwen2.5‑0.5B. Each optimizer update used four examples. The baseline processed all four together. The second variant processed two at a time and accumulated their gradients before the same update. The five pairs alternated order and covered three seeds (`142`, `317`, `812`). We kept the model revision, train split, thread count and evaluation corpus fixed. All ten adapters reloaded successfully.

| Median of five observations per configuration | Four at once | Two at once |
| --- | ---: | ---: |
| Optimizer time | 45.50 s | 52.72 s |
| Input throughput | 187.26 tok/s | 161.62 tok/s |
| Peak process RSS | 3.94 GiB | 3.74 GiB |
| Exact intent selections | 140/200 | 140/200 |

The adapters scored 139–154 of 200 across all runs. The base model scored 66 of 200. Peak RSS includes model load and evaluation. Preserve the default batching on systems with enough RAM. The JSON contains ranges, per-language counts, model and dependency identifiers, and guest load. Independent hosts, native versus guest, and the 1.5B profile have separate acceptance criteria.

To regenerate the table, run `python3 -B training/benchmark_table.py --compare docs/CPU-INTENT-AUDIT-RESULTS.json`. The [exact trial program](experiments/cpu-lora-microbatch-trial.py) ran in a scratch directory beside the trainer, checkpoint helper, validation script and corpus. It takes the unpacked offline payload, seed, microbatch and a new output directory in that order. [All runs](CPU-INTENT-AUDIT-RESULTS.json) · [Charts](https://zoriyai.github.io/Robot-System/#intent-audit-results)

### Qwen2.5‑1.5B with two batch settings

A separate 32 GiB QEMU/KVM guest with four vCPUs compared Qwen2.5‑1.5B on the same 200 held-out requests. Each run used 32 training examples for four epochs. Five pairs alternated order across seeds 142, 317, and 812. All ten adapters reloaded. The number of correct answers matched within every pair.

| Median of five runs | Four examples at once | Two examples at once |
| --- | ---: | ---: |
| Peak process RSS | 10.22 GiB | 9.77 GiB |
| Optimizer time | 169.59 s | 191.15 s |
| Input throughput | 50.24 tok/s | 44.57 tok/s |
| Correct intent selections | 178/200 | 178/200 |

The frozen model correctly selected 73 of 200 intents. The ten adapters scored 170–180. Two examples at a time lowered peak RSS in all five pairs. The median paired reduction was 0.46 GiB. The optimizer took longer in four pairs and less time in one. Regenerate the summary with `python3 -B training/benchmark_table.py --compare docs/CPU-LORA-15B-PAIRED-RUNS.json`. [All runs](CPU-LORA-15B-PAIRED-RUNS.json) · [Ranges and paired differences](CPU-LORA-15B-PAIRED-SUMMARY.json)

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

## Native CPU and KVM on the same machine

Five alternating pairs trained Qwen2.5‑0.5B with the same pinned weights, the same examples and evaluation set, the same four host CPU threads, and a 31.34 GiB memory cap without swap. The QEMU guest had 32 GiB allocated and four vCPUs. Native Ubuntu 26.04 used Python 3.12.14. The Ubuntu 24.04 guest used Python 3.12.3. Each pair produced the same adapter SHA‑256 and held-out score.

| Median, five runs per environment | Native | QEMU/KVM |
| --- | ---: | ---: |
| Optimizer time | 43.92 s | 47.30 s |
| Input throughput | 193.98 tok/s | 180.12 tok/s |
| Peak process RSS | 3.96 GiB | 3.93 GiB |
| Exact intent selections | 140/200 | 140/200 |

The guest finished the optimizer phase sooner in two pairs and later in three. This comparison measures the two complete environments, including their differences in Ubuntu and Python. The report gives run order, model and fixture hashes, elapsed times, accuracy and background load. Use the [same trial program](experiments/cpu-lora-microbatch-trial.py) and [locked dependencies](#reproduce-training-and-check-200-requests) when repeating it. [Native and KVM runs](CPU-LORA-NATIVE-KVM-RESULTS.json)

## Batch grouping and memory

On the local 32 GiB KVM guest, we grouped differently sized examples to reduce the padding that PyTorch processes. Three paired seeds used the same training content and four vCPUs. Median padded input positions dropped from 15,836 to 10,668 and median process peak RSS from 6.00 to 5.09 GiB. Optimizer time was 71.83–83.45 s with shuffling and 53.24–106.50 s with grouping. Independent exact-answer scores varied by seed. The trainer continues to use shuffling.

[All pilot runs](CPU-LENGTH-GROUPING-RESULTS.json) · [Transformers batching documentation](https://huggingface.co/docs/transformers/trainer_recipes#group-samples-by-length)
