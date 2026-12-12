# Model Server

[Русская версия](MODEL-SERVER-DESIGN.ru.md) · [Open the interactive prototype](model-server-preview.html) · [Documentation](README.md)

[Run Model Server](MODEL-SERVER.md)

Model Server is an x86‑64 installation profile for running a GGUF on an Ubuntu VM with CPU and RAM. On your computer, OpenCode opens the project and runs its tools. The rented VM processes requests and streams responses through an SSH tunnel. The profile starts at **32 GiB of provisioned RAM**, with 64 GiB as the next preset.

## From installation to the first task

| Screen | Action | What it shows |
| --- | --- | --- |
| **Profile** | Choose Model Server alongside Robot X and CPU fine-tuning. | What runs on the VM and what runs on your computer. |
| **Virtual machine** | Connect to a rented Ubuntu 24.04 x86‑64 VM or use the local QEMU lab. Choose 32, 64, 96, 128 GiB, or enter a custom size. | The verified SSH host key, CPU instructions, CPU quota, RAM and available disk. A rental plan labeled 32 GB may offer less than 32 GiB. |
| **Model library** | Choose the catalog, paste a public Hugging Face link, or upload a GGUF. Activate the model from the library. | Download size, disk capacity, estimated RAM, verified revision, and the active model. |
| **Startup** | Wait for file verification, weight loading, and a first reply. | Transfer progress, memory checks, and startup errors. |
| **OpenCode** | Copy the connection details for the selected model and send a test message. | Whether the tunnel is open, which model the VM serves, and whether the tested response reached OpenCode. |

Viewfinder Studio prepares the local QEMU VM with a separate disk and cloud-init. For a rented VM, install Model Server from the provider console or an SSH session with a verified host key. [cloud-init NoCloud](https://docs.cloud-init.io/en/latest/reference/datasources/nocloud.html) · [External verification](MODEL-SERVER.md#verify-on-a-rented-vm)

```mermaid
flowchart LR
    Studio["Viewfinder Studio"] --> Setup["VM setup and model manager"]
    OpenCode["Local OpenCode"] --> Tunnel["SSH tunnel"]
    Tunnel --> Server["One active CPU llama-server"]
    Library["Verified GGUF library"] --> Server
    OpenCode --> Project["Local project and tools"]
```

## One active model

1. Hugging Face imports pin the revision and verify the size and SHA‑256 of every shard. Files stay in staging until the GGUF header check passes and the server adds the complete model to the library. [Hugging Face file download](https://huggingface.co/docs/huggingface_hub/package_reference/file_download)
2. The server serializes all model mutations. It rejects simultaneous activation and stop requests with an operation conflict.
3. Close admission, drain the current request with a deadline, stop the only inference unit and check its service cgroup is empty. Recheck available memory and context cost after this stop. Launch the selected model only after the check succeeds.
4. Publish the model as active after health, identity and a short streaming generation all pass. Configuration export uses that exact model ID. The API gateway checks the requested ID against the active ID before forwarding. A stale OpenCode configuration receives a clear error.
5. The dashboard checks the engine identity when it starts. If loading fails, the controller stops the engine and keeps the library intact for another activation.

The memory decision uses GGUF metadata and a model-specific working-set estimate. Budget for the weights, KV cache and any recurrent state, runtime buffers including CPU tensor repacking, and an OS reserve. Read guest `MemAvailable` and effective cgroup headroom alongside the provisioned RAM tier. Set `MemoryHigh`, `MemoryMax` and `MemorySwapMax=0` on the inference unit, bound the request queue, and start with one inference slot. [systemd resource control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)

## CPU engine and OpenCode connection

- Ship a pinned `llama-server` and `llama-bench` build with checksums and an installed-library check. Keep a compatibility variant and select optimized kernels from the guest's actual CPU capability. Calibrate decode threads and batch threads against the vCPU quota. Start with one slot and zero GPU layers. Benchmark KV quantization and NUMA policies on suitable hardware before enabling them in a preset. [llama.cpp build options](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md) · [llama-server options](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
- Bind the inference endpoint to guest loopback. Use a pinned SSH host key and local forwarding. OpenCode connects to `http://127.0.0.1:<local-port>/v1`. The export names the active model and uses the provider schema for the installed OpenCode version. The v1 custom provider uses `@ai-sdk/openai-compatible`. Apply the export at project scope when requested. Prompts and content supplied to the model travel to the VM. [OpenSSH local forwarding](https://man.openbsd.org/ssh#L) · [OpenCode v1 provider](https://opencode.ai/v1/docs/providers/#llamacpp) · [OpenCode v2 custom provider](https://opencode.ai/docs/providers/#custom)
- A VM can keep incurring provider charges after the model stops. The UI shows separate **Model stopped** and **VM running** statuses when it has both facts.

## Which models to try

The sizes below sum the GGUF files at the linked revisions. They exclude the runtime memory budget and optional vision or draft-model files. The RAM tiers are starting points. Check context and effective headroom before activation.

| Candidate | GGUF on disk | Starting VM and context |
| --- | ---: | --- |
| [Qwen3-Coder-30B-A3B Instruct Q4_K_M](https://huggingface.co/ggml-org/Qwen3-Coder-30B-A3B-Instruct-GGUF/tree/ef85c7f175f00be8af4e1de0c14e59ce7e5d0db3) | 16.75 GiB | 32 GiB, 8K. First coding candidate for the minimum tier. |
| [Qwen4-35B-A3B Q4_K_M / Q8_0](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF/tree/a13293c9b6e09d4a3d767b3f5cad8e0b8491eb11) | 30.64 / 45.64 GiB | 64 GiB, start at 16K with Q4. Check the Q8 variant and Qwen4's PLE working set separately. |
| [Qwen3-Coder-Next Q4_K_M](https://huggingface.co/Qwen/Qwen3-Coder-Next-GGUF/tree/b82fb7382639d97b38fa7672e526c760c2fb358e) | 45.09 GiB | 64 GiB, start at 8K if the memory check passes. Compare tool use on the same coding tasks. |
| [gpt-oss-120b MXFP4](https://huggingface.co/ggml-org/gpt-oss-120b-GGUF/tree/f59990363fbbb67f01bce03e5e7bf0929e3e320b) | 59.03 GiB | 96–128 GiB. The weights alone leave 4.97 GiB on a 64 GiB plan. |

## Measurements and showcase

The showcase pairs a recording of **select the VM → activate a model → complete a local OpenCode task** with the benchmark conditions and downloadable evidence. A CPU comparison records the exact GGUF, engine, CPU model and instructions, vCPU count and quota, RAM, storage, context and thread settings.

- Chart prompt processing and generation separately. Report time to first visible response, load time, guest memory pressure and whether the process swapped. Use repeated cold and warm measurements for the cloud comparison and keep raw samples. [llama-bench methodology](https://github.com/ggml-org/llama.cpp/blob/master/tools/llama-bench/README.md)
- Report whether the model completed fixed tasks that require reading, editing and checking a local project. Attach the observed tool calls and deterministic task outcomes. For a rental comparison, divide total billed VM time, storage and transfer costs by accepted tasks.
- The installation profile is ready for release verification when the actual installer, model registry, serialized switch and client connection pass together. Exercise concurrent activation, insufficient RAM, stop failure, interrupted download, crash recovery and OpenCode tool execution. Assess one provider VM separately from QEMU.

### 64 GiB lab

Ubuntu 24.04 in QEMU/KVM on a Core i5‑13400F, 64 GiB provisioned RAM, 8 vCPUs and the llama.cpp b13171 CPU build. SHA‑256-verified weights were staged in guest tmpfs. Rates average three short runs at eight threads, with 64 prompt tokens and eight generated tokens.

| Model | Weights, GiB | Prompt tok/s | Generation tok/s | First visible content, s | Peak RSS, GiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Qwen3.8-27B Q4_K_M](https://huggingface.co/Qwen/Qwen3.8-27B) | 15.66 | 7.62 | 1.59 | 6.32 | 27.51 |
| [Qwen3-32B Q4_K_M](https://huggingface.co/Qwen/Qwen3-32B) | 18.81 | 5.61 | 1.54 | 3.05 | 34.82 |
| [Qwen3-4B Q4_K_M](https://huggingface.co/Qwen/Qwen3-4B) | 2.33 | 81.12 | 14.05 | — | — |
| [Nemotron 3.5 Bolt 74B-A9B](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB-GGUF) | 20.51 | 11.65 | 5.51 | 4.09 | 22.14 |

First visible content is the median of short SSH-tunneled requests to the already running server with an 8,192-token context and one slot. RSS shows the process peak after these requests. A dash marks an unavailable measurement.

```bash
llama-bench -m "$MODEL_GGUF" -t 8 -p 64 -n 8 -r 3 -ngl 0 -o json
```

OpenCode 1.19.0 accepted the local provider configuration. The file read-and-edit trial reached its time limit. The engine spent 169.22 seconds processing 1690 input tokens.

The synthetic test compares throughput across GGUFs. Coding quality, long OpenCode prompts and rented VM plans need separate runs.

This build rejected the Ollama GLM‑4.7‑Flash GGUF with architecture `glm4moelite`. A longer synthetic Qwen3‑32B run reached its 390-second time limit. See [JSON](MODEL-SERVER-RESULTS.json) for exact hashes, results, and variation.

### Linux kernel and runtime

The Robot X kernel brings up x86‑64 paging, VirtIO block I/O, timer interrupts, and a freestanding console with eight calls behind interrupt `0x80`. The Model Server guest boots Ubuntu Linux and executes llama.cpp in user space with the CPU features exposed by KVM. Rebuilding Robot X would affect boot and device handling in that profile. Decode performance on Model Server depends on the Linux guest, the llama.cpp backend, and the memory subsystem. [Robot X kernel source](../kernel/kernel.c) · [Robot X ABI](../kernel/user_abi.h) · [Model Server launcher](../model_server_vm.py)

| Qwen3‑4B trial | Baseline | Variant | What was measured |
| --- | ---: | ---: | --- |
| N‑gram decoding, 32 GiB and 4 vCPUs | 13.36 tok/s | **21.66 tok/s** | Median of four managed API requests per variant. Same model, settings and 125 generated tokens. All eight repeated JSON responses matched the expected data. Median request time dropped from 9.42 to 5.82 s. |
| Disable repacking, 64 GiB and 8 vCPUs | 14.05 tok/s | **16.50 tok/s** | Mean of three warm samples per variant, `llama-bench -t 8 -p 64 -n 8 -r 3 -ngl 0`. |
| Guest `preempt=none`, 32 GiB and 4 vCPUs | 13.61 tok/s | 13.49 tok/s | Median of three requests per condition, with identical stop length. The test prompt failed the exact JSON check in all variants. |
| Pin own QEMU threads to six physical P-cores | 13.61 tok/s | 13.41 tok/s | Median of three requests with the same guest kernel and fixture as the preemption trial. |
| Q8 context cache, 32 GiB and 4 vCPUs | 3,688 MiB RSS | 3,151 MiB RSS | At an 8K allocation with Flash Attention on, both variants extracted the exact record in two requests with 1,781 input tokens. Median decode went from 8.87 to 9.40 tok/s. Median whole request time rose from 41.75 to 60.85 s. The Q8 setting is available for memory savings. |

The Ubuntu guest already exposes KVM clock, dynamic preemption, THP and a single NUMA node. In the scheduler trial, the engine held about 2.34 GiB in file-backed resident pages. None of the requests recorded a major fault, cgroup memory-high event, OOM or CPU throttling. Guest kernel CPU time was below 0.1% of engine CPU time in these samples. A separate `THP=always` trial on the 64 GiB VM was slower and noisy, so the installation keeps the stock `madvise` policy. Measured results help decide whether to spend time on a custom Linux build for a different workload or topology. [Linux THP](https://docs.kernel.org/admin-guide/mm/transhuge.html) · [Linux preemption and boot options](https://www.kernel.org/doc/html/latest/admin-guide/kernel-parameters.html) · [Memory controller](https://docs.kernel.org/admin-guide/cgroup-v2.html) · [Raw observations](MODEL-SERVER-RESULTS.json)

For the confirmed inference settings, start Model Server, activate the pinned Qwen3‑4B GGUF at 8K context with four generation threads and three prompt threads, set weight repacking to **Off**, and send a request to copy the same JSON array of eight repeated objects. Compare **Standard** and **Repeated code · n-gram** at `temperature: 0`, `seed: 42` and `max_tokens: 160`. Decode the JSON before comparing it. Include fresh, non-repetitive prompts before adopting this setting more broadly. [Engine decoding options](https://github.com/ggml-org/llama.cpp/blob/b13171/docs/speculative.md) · [Trial parameters and samples](MODEL-SERVER-RESULTS.json)

As a bandwidth reference, a full scan of the 2.50 GB Qwen3‑4B weight image per output token at 500 tokens/s implies 1.25 TB/s of reads. This is an illustrative calculation. Architecture, reuse, kernels and speculative acceptance determine how many bytes are actually read per output token. BitNet and T‑MAC use specialized kernels with ternary or very low-bit weights. They are candidates for a separate benchmark with an exact model and the same file-tool tasks. [BitNet runtime](https://github.com/microsoft/BitNet) · [T‑MAC](https://github.com/microsoft/T-MAC)

### Compare CPU backends

In the same 32 GiB, four-vCPU Ubuntu guest, a four-thread copy test with two 512 MiB buffers moved a median of **41.62 GB/s** when counting bytes read and written. Treat it as a reproducible memory-copy reference for this guest. The CPU engine comparison used the same GGUF per model, an eight-thread comparison above uses a separate VM, and the rates below average three warm `pp128` and `tg64` samples with Flash Attention disabled.

| GGUF | CPU engine and setting | Prompt tok/s | Generation tok/s |
| --- | --- | ---: | ---: |
| Qwen3‑4B Q4_K_M | llama.cpp b13171, mmap, repacking off | 66.41 | 13.94 |
| Qwen3‑4B Q4_K_M | ik_llama.cpp, mmap, repacking off | **88.47** | 13.93 |
| Qwen3‑4B Q4_K_M | llama.cpp b13171, heap, repacking off | 62.02 | 13.53 |
| Qwen3‑4B Q4_K_M | ik_llama.cpp, mmap, repacking on | 77.92 | 13.90 |
| Qwen3‑0.6B Q8_0 | llama.cpp b13171, mmap, repacking off | 305.75 | **53.21** |
| Qwen3‑0.6B Q8_0 | ik_llama.cpp, mmap, repacking on | **644.78** | 52.70 |

The fork improves prompt processing in these synthetic cases. Generation speed is close to the pinned engine and the Model Server keeps b13171 for its verified client workflow. The Qwen3‑0.6B fixture is used for transport and performance checks. [Fork revision](https://github.com/ikawrakow/ik_llama.cpp/tree/40d4ad0bf0febae50bf9893b9ea82cbe8799402d) · [Full parameters and samples](MODEL-SERVER-RESULTS.json)

### Beta.5 performance and tool checks

On the Intel Core i5‑13400F lab, six interleaved pairs used the same Qwen3‑4B, 8,192-token context, 32 GiB QEMU VM, four generation threads, three prompt threads, F16 context cache, and weight repacking off. Standard decoding had a median of 13.66 generated tok/s (13.39–13.86). N‑gram reached 22.28 (21.63–22.65). Median whole-request time went from 9.67 to 6.75 s. All twelve repeated JSON replies matched. The camera tool check passed all three attempts and the real Chromium panel showed both steps passing. [Paired measurements](MODEL-SERVER-RESULTS.json) · [Watch the speed GIF](assets/model-server-speed-preview.en.gif)

### CPU build and weight mapping

Six alternating pairs compare the standard Ubuntu package of llama.cpp b13171, which selected its Alder Lake backend, with a static `GGML_NATIVE=ON` build from the same source tag. The compiler also changed, from GCC 11.4 to 13.3. Both used the same Qwen3‑4B Q4_K_M weights on a 32 GiB, four-vCPU QEMU/KVM guest. Median synthetic generation was **13.25 and 13.32 tokens/s**. Prompt processing on 256 tokens was **60.34 and 59.29 tokens/s**. The distributions overlap. Model Server continues to use the packaged build. [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171)

We also compared three ways to load warm weights in the guest. All 24 answers were exact. The private tmpfs mount used Linux transparent huge pages, confirmed by 2,430,976 KiB in `ShmemPmdMapped`.

| Weight access | Median engine ready | Repeated JSON | Registry lookup |
| --- | ---: | ---: | ---: |
| Disk file mapped with mmap | 1.00 s | 13.31 tok/s | 8.48 tok/s |
| Disk file read into the heap | 2.02 s | 13.08 tok/s | 8.65 tok/s |
| Private tmpfs mapping with huge pages | 1.01 s | 13.27 tok/s | 8.56 tok/s |

The measured ready interval starts after the file is already warm or copied into tmpfs. Linux PSS in the JSON describes the test process and divides shared pages between processes. The warm mmap setup already shared its weight pages with the guest's idle service. The tmpfs and kernel settings were confined to the experiment in the guest. [Raw paired series](MODEL-CPU-MEMORY-MODES.json) · [Linux THP documentation](https://docs.kernel.org/admin-guide/mm/transhuge.html) · [Linux tmpfs documentation](https://docs.kernel.org/filesystems/tmpfs.html)

## Recent agent retest

The task reconstructs the state of simulated cameras from a journal. Both agents had to validate events, keep the first usable event for each sequence, replay in order, and preserve the input. They received identical starting files and instructions. The grader checked ten independent cases against the file saved by each session.

| Session | End-to-end time | Checks | File on disk |
| --- | ---: | ---: | --- |
| Codex Luna | 55.60 s | 10/10 | Edited |
| OpenCode with local Huihui Qwen3.5 9B | 510 s limit | 2/10 | Starter |
| Separate OpenCode follow-up with a shorter instruction | 235 s limit | 2/10 | Starter |

We also called the same resident model directly. A test harness applied the returned Python to an isolated directory and ran the same scorer. With feedback from visible tests, its score rose from 5/10 to 7/10. The independent cases stayed hidden from the agents.

[Showcase recording](https://zoriyai.github.io/Robot-System/#agent-comparison) · [GIF](assets/agent-journal-replay.en.gif) · [All attempt data](AGENT-JOURNAL-REPLAY-RESULTS.json)

### The same task in Codex Luna and OpenCode

[![Recorded Codex Luna and OpenCode comparison](assets/model-agent-comparison.png)](assets/model-agent-comparison.en.gif)

The two clients started together from identical files. The task was to fix a camera journal reducer that accepts events out of order. It had to ignore malformed events, keep the first valid event at each sequence number, replay resets, and keep the original input unchanged. Each edit was checked with the same four visible tests and ten independent edge cases. The animation time-compresses captured tool events and keeps the actual elapsed timestamps.

| Run | Whole task | Visible suite | Independent checks |
| --- | ---: | --- | ---: |
| Codex Luna, medium, final paired run | 38.97 s | Passed | 10/10 |
| OpenCode, resident Qwen3.5‑9B on GPU, warm prompt, 4,096-token limit, thinking off | 50.66 s | Passed | 9/10 |
| OpenCode, Qwen3‑4B in the 32 GiB CPU guest, N‑gram and 4/3 threads | 350.12 s deadline | Failed | 4/10 |

The GPU run missed the independent case with frames that are not dictionaries. Its beta.5 trial with a 2,048-token budget hit that limit before editing. On the CPU guest, the first OpenCode turn spent 79.85 s processing 3,099 input tokens. The repeated JSON speed test has a different prompt and workload. [Fixture hashes, earlier trials, and recorded events](MODEL-SERVER-RESULTS.json) · [Watch the GIF](assets/model-agent-comparison.en.gif)

### Other execution profiles and GPU reference

- **Robot simulator.** The camera prompt now carries device ID, registry generation and the camera operation schema. The live Ollama A/B cut median prompt size from 477 to 136 tokens and median request latency from 2.138 to 2.014 s, with four correct actions in each variant. The simulator still checks the action against the authoritative registry and lease.
- **CPU LoRA.** The same 20 GiB Qwen2.5‑0.5B payload took 47.16 s with four vCPUs and 56.75 s with eight. Both runs used 8,520 input tokens and 32 steps, got 24/32 held-out examples correct and reloaded the adapter. These are two observations, with no change to the training default.
- **RTX 5090 reference.** PCIFIC reports 1,082.9 effective tokens/s for one stream and 1,439.1 aggregate at concurrency 16, using Qwen4‑35B‑A3B NVFP4, specialized Blackwell CUDA kernels and DFlash2. These are the external GPU engine's results on its own test setup. [PCIFIC measurements](https://business.pcific.ai/blogs/perence) · [Perence source](https://github.com/PcificLtd/perence)

### 32 GiB transport fixture

On a QEMU/KVM Ubuntu 24.04 guest with four vCPUs on an Intel Core i5-13400F, the verified SSH tunnel carried the model ID and a complete streaming response. The fixture was Qwen3-0.6B Q8_0. The b13171 Ubuntu archive selected the Alder Lake CPU backend. A minimal Ubuntu guest needed the distro's `libgomp1` dependency before the packaged engine could start. [Engine release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) · [Recorded results and hashes](MODEL-SERVER-RESULTS.json)

| Threads | Prompt, 256 tokens (tok/s) | Generation, 64 tokens (tok/s) |
| ---: | ---: | ---: |
| 1 | 99.71 | 20.79 |
| 2 | 191.67 | 36.44 |
| 4 | 291.44 | 52.16 |

Each rate averages three `llama-bench` repetitions. The short streamed check reached its first content in 0.080 s through local SSH. Use this row for transport calibration. Evaluate larger models separately.
