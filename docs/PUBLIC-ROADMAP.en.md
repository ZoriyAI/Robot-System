# Release Audit and Tasks for Participants

[Русский](PUBLIC-ROADMAP.md) · [English documentation](README.md)

[Release Map](ROADMAP.en.md) · [Change History](../CHANGELOG.md) · [Beta Criteria](RELEASING.en.md) · [Installer and Workspace](STUDIO.en.md) · [Measurements](BENCHMARKS.en.md)

The audit accounts for an independent review by local Huihui and a check of the source code, artifacts, and live Codex scenarios. The workflow is designed for a visitor opening the repository for the first time who wants to quickly see a working result.

| Priority | Gap Being Closed | Measurable Result |
| --- | --- | --- |
| Ready for Beta | First launch and memory restoration | Public ZIP, installable ISO, and verification of two cold boots on each PR. |
| Ready for Beta | Publication of measurements | Time, tokens per second, RSS, loss, and quality from guest receipts in Markdown, JSON, and CSV. Conditions and sample size are specified separately. |
| Ready for Beta | Cancellation and launch requirements | Studio explains operation requirements and stops its own group of processes. |
| Ready for Beta | Capabilities visible on the first screen | The site leads to Studio, ISO, Skills/MCP, and the release map. In both README versions, grounded examples with commands and real output are available. |
| Verified in the source build | Studio first launch and checklist visibility | Present workspace, setup, and tools as separate entry points; show guest checklist progress across a cold boot; check only the edited form. |
| P1 | Interrupted-task recovery | Show the previous result, explain that the user is starting a fresh attempt, then carry forward the original inputs with a new request ID. A repeated click must not enqueue twice. |
| P1 | Studio languages and skills | Switch English and Russian without losing a filled form or the current guest view. Then add skill version browsing and validation with a live call via the existing queue. |
| P1 | Profile guest responsiveness | Measure boot-to-console and journal status with the same disk contents and fixed RAM, QEMU accelerator, and CPU allocation. Keep CPU training separate and publish the raw repetitions. |
| In beta | Journal recovery and task cancellation | Checks for interrupted writes, middle damage, and legacy disks. Task cancellation, independent snapshots, and virtual drive limits. |
| P1 | One scenario through MCP and Robot X | One ID from the skill call to checkpoint recovery after a cold boot. |
| P1 | Independent tutorial launch | Studio checks official Ubuntu. The next goal is a simplified offline package preparation on another machine. |
| P1 | Limited hypervisor and device compatibility | Native VMware Workstation launch, launch on a chosen motherboard, and confirmed work of specific sensors with a stop check. |
| P1 | No verified Studio installation on Windows/macOS | A separate artifact and a check on each host, or an explicit instruction to launch a Linux guest with a supported hypervisor. |
| P1 | Need for independent performance measurements | Repetitions on each configuration, median, and spread. Comparison with standard Ubuntu at the same CPU, core count, model, dataset, and RAM. |
| P1 | Public showcase needs first external reproductions | A reproducible launch report on another machine with configuration, screenshot, and JSON. Task forms and Discussions give visitors room for reports and questions. |
| P2 | For a live robot, skills, MCP, external tasks, and multimedia are needed | In Beta, tasks, MCP, and the virtual drive stop are checked. The next goal is independent scenarios for real devices, STT/TTS, video, and obstacle maps. |

For a first contribution, a translation of the interface to English, a screen check on another width, an independent repeat of one CPU run, and documentation of a native VMware launch are suitable. Specify the release version, hypervisor, RAM, and number of vCPUs. The public report should not contain tokens, local paths, journals with personal notes, or the names of your devices. [Contribution to the Project](../CONTRIBUTING.md) · [Discussions](https://github.com/ZoriyAI/Robot-System/discussions)

## Community problem research — CPU/RAM training and robot reliability

These are source-linked external reports, not confirmed Robot-System defects. Use the existing trainer, Studio, task queue and local review; no new bridges.

| External report | What to reproduce here | Acceptance evidence |
| --- | --- | --- |
| [LLaMA-Factory #8982: CPU-only LoRA appears stuck](https://github.com/hiyouga/LlamaFactory/issues/8982) | Confirm FP32 and actual CPU thread count; distinguish runtime setup, loading, first step, evaluation and adapter reload. | Real QEMU/KVM run showing stage and step output before the first epoch; no regression in held-out result. |
| [LLaMA-Factory #9531: CPU RAM grows during tokenization](https://github.com/hiyouga/LlamaFactory/issues/9531) | Our Qwen text corpus is different; check cached evaluation tensors and large text corpus preprocessing separately. | Compare peak RSS and quality on identical input; no claim of Video-VQA support. Study bounded preprocessing of larger datasets before adding it. |
| [LLaMA-Factory #10935: training throughput metrics](https://github.com/hiyouga/LlamaFactory/issues/10935) | Extend the existing benchmark experiment in [#22](https://github.com/ZoriyAI/Robot-System/issues/22), not a second benchmark harness. | Repeated native CPU vs VM measurements, dtype, RAM/RSS, input tokens/s and held-out quality. |
| [Nav2 #6426: cancellation before acknowledgement](https://github.com/ros-navigation/navigation2/issues/6426) | Test loss of reply, cancellation and same-ID replay on our simulator only. Coordinate with [#42](https://github.com/ZoriyAI/Robot-System/issues/42). | Deterministic race tests and durable outcomes; no new claims about physical robot safety. |

Local agent handoff: run the existing source checks and a real CPU LoRA guest with a freshly prepared offline payload. Reproduce the old and new behavior, preserve raw receipts under the existing run paths, measure the memory effect rather than assuming it, and update both root READMEs only when verified. A source change, mocked UI test or external issue does not prove a guest result.

Next CPU/RAM validation: compare microbatch 4/2/1 at the same effective batch and seed on 0.5B and 1.5B fixtures, then test indexed Qwen2.5-7B without a GPU if RAM/disk permit. Record timing, RSS and quality, including failures. Packaging is not proof of training capacity. Continue #22 with native CPU vs guest baseline; then prioritize resumable training and user corpora.

## Proposed next-release track: affordable local AI training

Coordinate with the beta.4 delivery PR #46; do not block or overwrite its showcase/packaging work. The CPU training changes in #45 are a separate candidate, not an already published release.

| Target (proposed, evidence-gated) | User problem and direct work | Release gate |
| --- | --- | --- |
| Next training beta after beta.4 | RAM guard, indexed weights, live progress, gradient accumulation, optional activation recomputation; existing trainer only | CI at exact SHA; real CPU LoRA adapter reload/quality; matched 0.5B/1.5B baseline; try 7B only when resources suffice |
| v0.2.0-rc.1 | Interrupted training loses work; user's own dataset; measurable CPU/RAM capacity | Atomic adapter + optimizer + RNG + cursor checkpoints, explicit resume on same guest disk, independent quality split and native CPU vs VM comparison (#22), documented compatibility |
| Subsequent performance release | CPU bandwidth/threads, kernel overhead, optional limited-VRAM GPU assistance | Profile bottleneck first (#44 for Robot X); compare native Linux at matched CPU/RAM/workload; validate numerical results and transfer overhead; no claim that training runs inside the custom kernel until demonstrated |

Local workers own reproduction, implementation, source search, repeated native/QEMU runs and compact receipts. Cloud review checks hypotheses and release gates, not repeated log reading. Search user reports such as [CPU RAM preprocessing #9531](https://github.com/hiyouga/LlamaFactory/issues/9531), [model loading memory #48285](https://github.com/huggingface/transformers/issues/48285) and [resume difficulty #9766](https://github.com/hiyouga/LlamaFactory/issues/9766). Upstream environments differ; reproduce the relevant class of problem here, not the exact foreign bug by assertion. Update both README problem catalogs only for demonstrated solutions. Preserve the existing physical robot restrictions. No new bridges.
