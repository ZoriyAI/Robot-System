# Model Server

[Русская версия](MODEL-SERVER-DESIGN.ru.md) · [Open the interactive prototype](model-server-preview.html) · [Documentation](README.md)

[Run Model Server](MODEL-SERVER.md)

Model Server is an x86‑64 installation profile for running a GGUF on an Ubuntu VM with CPU and RAM. On your computer, OpenCode opens the project and runs its tools. The rented VM processes requests and streams responses through an SSH tunnel. The profile starts at **32 GiB of provisioned RAM**, with 64 GiB as the next preset.

## From installation to the first task

| Screen | Action | What it shows |
| --- | --- | --- |
| **Profile** | Choose Model Server alongside Robot X and CPU fine-tuning. | What runs on the VM and what runs on your computer. |
| **Virtual machine** | Connect to a rented Ubuntu 24.04 x86‑64 VM or use the local QEMU lab. Choose 32, 64, 96, 128 GiB, or enter a custom size. | The verified SSH host key, CPU instructions, CPU quota, RAM and available disk. A rental plan labeled 32 GB may offer less than 32 GiB. |
| **Model library** | Add a GGUF from Hugging Face or upload files. Select the entry and click **Activate**. | File size, format, download status, verified revision and hashes, recommended context, and the active model. Stored and running are distinct statuses. |
| **Startup** | Watch provisioning, file verification, memory checks, weight loading and warm-up. | An elapsed timer for boot, byte progress for downloads with a known total, and actionable messages for SSH, disk, memory and engine errors. |
| **OpenCode** | Copy the connection details for the selected model and send a test message. | Whether the tunnel is open, which model the VM serves, and whether the tested response reached OpenCode. |

Viewfinder Studio is the local control panel. A rented VM uses the provider's Ubuntu image and SSH. The QEMU lab uses an isolated overlay and cloud-init. Before the first successful SSH connection, Studio shows that it is waiting and offers the provider console. After connecting it can show reported boot and initialization stages. [cloud-init NoCloud](https://docs.cloud-init.io/en/latest/reference/datasources/nocloud.html)

```mermaid
flowchart LR
    Studio["Viewfinder Studio"] --> Setup["VM setup and model manager"]
    OpenCode["Local OpenCode"] --> Tunnel["SSH tunnel"]
    Tunnel --> Server["One active CPU llama-server"]
    Library["Verified GGUF library"] --> Server
    OpenCode --> Project["Local project and tools"]
```

## One active model

1. Downloads use disk storage on the VM. Hugging Face imports pin the revision and check every required GGUF shard before marking it stored. Local uploads complete into a staging file before validation. Preflight checks the declared architecture against the selected engine and probes the chat template. [Hugging Face file download](https://huggingface.co/docs/huggingface_hub/package_reference/file_download)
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

First visible content is the median of short SSH-tunneled requests to the already running server with an 8,192-token context and one slot. RSS shows the process peak after these requests. A dash marks an unavailable measurement.

```bash
llama-bench -m "$MODEL_GGUF" -t 8 -p 64 -n 8 -r 3 -ngl 0 -o json
```

OpenCode 1.19.0 accepted the local provider configuration. The file read-and-edit trial reached its time limit. The engine spent 169.22 seconds processing 1690 input tokens.

Use these figures to compare the measured GGUFs on this machine. Long OpenCode prompts, different memory and rented CPU plans need separate runs.

This build rejected the Ollama GLM‑4.7‑Flash GGUF with architecture `glm4moelite`. A longer synthetic Qwen3‑32B run reached its 390-second time limit. See [JSON](MODEL-SERVER-RESULTS.json) for exact hashes, results, and variation.

### 32 GiB transport fixture

On a QEMU/KVM Ubuntu 24.04 guest with four vCPUs on an Intel Core i5-13400F, the verified SSH tunnel carried the model ID and a complete streaming response. The fixture was Qwen3-0.6B Q8_0. The b13171 Ubuntu archive selected the Alder Lake CPU backend. A minimal Ubuntu guest needed the distro's `libgomp1` dependency before the packaged engine could start. [Engine release](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) · [Recorded results and hashes](MODEL-SERVER-RESULTS.json)

| Threads | Prompt, 256 tokens (tok/s) | Generation, 64 tokens (tok/s) |
| ---: | ---: | ---: |
| 1 | 99.71 | 20.79 |
| 2 | 191.67 | 36.44 |
| 4 | 291.44 | 52.16 |

Each rate averages three `llama-bench` repetitions. The short streamed check reached its first content in 0.080 s through local SSH. Use this row for transport calibration. Evaluate larger models separately.
