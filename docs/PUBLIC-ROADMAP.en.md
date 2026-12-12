# Public roadmap

[Русский](PUBLIC-ROADMAP.md) · [Choose a workflow](USER-GUIDE.en.md) · [How we choose fixes](PROBLEM-DRIVEN.md) · [Weekly status](../monitoring/status.md)

Robot-System is an engineering preview for Linux x86‑64 and QEMU. The current results describe actual guest runs and browser checks. The roadmap also shows where an independent operator can help confirm a first run or reproduce a result.

## What you can reproduce now

| Problem | Workflow and result | How to reproduce |
| --- | --- | --- |
| A machine cannot start a live guest | Studio distinguishes missing KVM, access denied, and a driver that fails the API query. Preparing Robot X disks and ISO works without KVM. | [Host diagnostics](STUDIO.en.md#when-kvm-is-unavailable) |
| Power off or slow storage interrupts saved work | Robot X restores committed records on cold boot. The fault matrix covers 36 QEMU boots on VirtIO and AHCI in KVM and TCG. | [Storage regression](ROBOT-X-JOURNAL-BACKENDS-RESULTS.json) · [Console replay](https://zoriyai.github.io/Robot-System/#journal-write-replay) |
| A slow connection or lost session interrupts fine-tuning | The JSONL workflow resumes on the same Ubuntu guest disk. A test stopped at step 8 and recovered identical adapter and optimizer/RNG output. | [Recovered training run](SFT-RESULTS.json) · [Guide](CPU-TRAINING.en.md#resume-interrupted-cpu-lora-training) |
| Switching a model can leave a coding client disconnected | The 32 GiB local KVM test recovered the previous model and its provider connection after a failed switch. The panel shows a launch estimate and live Linux memory counters for the active model. | [Switching test](MODEL-ACTIVATION-RESULTS.json) · [Model Server guide](MODEL-SERVER.md) |
| Two clients share one Model Server | One request can wait for up to 12 seconds. In the test the second completed and the third received 429. | [Guest and browser evidence](MODEL-CLIENT-QUEUE-RESULTS.json) |
| Robot commands need a repeatable first check | Ubuntu serves a virtual camera, drive, Skills and an MCP tool. A guest test verifies the camera result and a separate Robot X boot reads the same task ID. | [Commands and recording](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result) |
| A retry must preserve the original result | The simulated queue keeps the initial result and one linked retry ID. Studio shows both. | [QEMU and browser run](STUDIO-SKILLS-RESULTS.json) |
| An external client needs to run a skill published in Studio | Studio and the external MCP client resolved the same task ID to one saved camera result. | [Live shared queue verification](STUDIO-MCP-SHARED-QUEUE-RESULTS.json) |
| A large model may exceed the VM's disk or RAM | The panel reads bounded metadata for the selected Hugging Face GGUF and estimates disk and RAM separately. | [Pre-download checks](MODEL-SERVER.md#compare-memory-before-downloading) |
| A large JSONL dataset takes memory just to load | The row index reduced Python validation allocations from 21.2 MiB to 1.5 MiB in five paired tests with 12,000 synthetic rows. | [Method and limits](CPU-TRAINING.en.md#how-jsonl-is-read-during-training) |

## Work that still needs evidence

| Problem to close | Passing result | Where to follow |
| --- | --- | --- |
| Unclear first start on another computer | An independent reader finishes the Linux installation unaided and shares the release and outcome. Start with Ubuntu and Fedora. | [External verification](RELEASING.en.md#external-verification) |
| An occasional Ubuntu TCG start stalls in CI | Five local starts per accelerator passed. Ten subsequent TCG guests in GitHub Actions reached readiness, and eight reports include the later verdict. A failing hosted receipt would locate the original stall. | [Local runs](UBUNTU-STARTUP-PHASE-RESULTS.json) · [Hosted runs](UBUNTU-HOSTED-STARTUP-FOLLOWUP-RESULTS.json) · [#37](https://github.com/ZoriyAI/Robot-System/issues/37) |
| Model Server behavior on an independently rented VM | The operator verifies SSH, memory admission, switching, OpenCode and library recovery on the same VM. | [Provider verification](MODEL-SERVER.md#verify-on-a-rented-vm) |
| Native VMware or physical robot | Verify the VMX and cold reopen in VMware Workstation. Physical devices need a specific board, adapter and a separately verified stop protocol. | [#33](https://github.com/ZoriyAI/Robot-System/issues/33) · [Compatibility roadmap](ROADMAP.en.md#verification-on-separate-test-systems) |
| Users need a speed and memory estimate for their setup | Repeat each workload under matched hardware and settings. Keep sample sizes, failures, median, range and quality with the result. | [#22](https://github.com/ZoriyAI/Robot-System/issues/22) · [Benchmark guide](BENCHMARKS.en.md) |
| Model commands cross tool and device boundaries | Keep the simulator operation allowlist explicit. Extend verified kernel fault containment and device checks against documented user problems. | [#54](https://github.com/ZoriyAI/Robot-System/issues/54) · [Virtual operation policy](ROBOT-AGENTS.en.md#model-operation-policy) |

An external report with the release, system, steps, and observed outcome helps close one of these items. [Report an issue](https://github.com/ZoriyAI/Robot-System/issues/new?template=user-problem.yml) · [Discuss your first run](https://github.com/ZoriyAI/Robot-System/discussions)
