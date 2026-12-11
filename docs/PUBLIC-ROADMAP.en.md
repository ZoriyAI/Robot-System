# Release Audit and Tasks for Participants

[Русский](PUBLIC-ROADMAP.md) · [English documentation](README.md)

[Release Map](ROADMAP.en.md) · [Change History](../CHANGELOG.md) · [Prerelease Criteria](RELEASING.en.md) · [Installer and Workspace](STUDIO.en.md) · [Measurements](BENCHMARKS.en.md)

The audit accounts for an independent review by local Huihui and a check of the source code, artifacts, and live Codex scenarios. The workflow is designed for a visitor opening the repository for the first time who wants to quickly see a working result.

| Priority | Gap Being Closed | Measurable Result |
| --- | --- | --- |
| Ready for Beta | First launch and memory restoration | Public ZIP, installable ISO, and verification of two cold boots on each PR. |
| Ready for Beta | Publication of measurements | Time, tokens per second, RSS, loss, and quality from guest receipts in Markdown, JSON, and CSV. Conditions and sample size are specified separately. |
| Ready for Beta | Cancellation and launch requirements | Studio explains operation requirements and stops its own group of processes. |
| Ready for Beta | Capabilities visible on the first screen | The site leads to Studio, ISO, Skills/MCP, and the release map. In both README versions, grounded examples with commands and real output are available. |
| Verified in the source build | Studio first launch and checklist visibility | Present workspace, setup, and tools as separate entry points; show guest checklist progress across a cold boot; check only the edited form. |
| Verified in beta.6 | Model library import and capacity | Import a split public GGUF and a local file in a 32 GiB QEMU guest, then check all four file hashes after a cold boot. [Receipt](MODEL-IMPORT-RESULTS.json) |
| P1 | Model Server on a rented Ubuntu VM | The collector and checklist are ready. Independent provider evidence needs to cover SSH, RAM rejection, model switching, OpenCode, and library recovery. [Verification checklist](MODEL-SERVER.md#verify-on-a-rented-vm) |
| P1 | Model Server through MCP | Call a simulator skill with a model served by Model Server, save the result in Robot X, and recover it after boot. |
| Verified in the source build | Retry and original result | The Ubuntu simulator keeps a failure and gives one linked ID for a new attempt, including repeated requests. [Receipt](STUDIO-SKILLS-RESULTS.json) |
| Verified in the source build | Studio languages and skills | The switch preserves the form and running guest. The Skills panel validates, publishes, and runs a specific version through the existing queue. [How to reproduce](STUDIO.en.md#language-and-skills) |
| Measured on one host | Robot X responsiveness | Five paired boots with the same disk bytes, CPU affinity, and QEMU/KVM. [Raw samples](ROBOT-X-RESPONSE.json) |
| In beta | Journal recovery and task cancellation | Checks for interrupted writes, middle damage, and legacy disks. Task cancellation, independent snapshots, and virtual drive limits. |
| P1 | Independent tutorial launch | Studio checks official Ubuntu. The next goal is a simplified offline package preparation on another machine. |
| P1 | Limited hypervisor and device compatibility | Native VMware Workstation launch, launch on a chosen motherboard, and confirmed work of specific sensors with a stop check. |
| P1 | No verified Studio installation on Windows/macOS | A separate artifact and a check on each host, or an explicit instruction to launch a Linux guest with a supported hypervisor. |
| P1 | Need for independent performance measurements | Repetitions on each configuration, median, and spread. Comparison with standard Ubuntu at the same CPU, core count, model, dataset, and RAM. |
| P1 | Public showcase needs first external reproductions | A reproducible launch report on another machine with configuration, screenshot, and JSON. Task forms and Discussions give visitors room for reports and questions. |
| P2 | For a live robot, skills, MCP, external tasks, and multimedia are needed | In Beta, tasks, MCP, and the virtual drive stop are checked. The next goal is independent scenarios for real devices, STT/TTS, video, and obstacle maps. |

For a first contribution, try another screen width, independently repeat a CPU run, or document a native VMware launch. The report collector records the release version, hypervisor, RAM, and vCPU count. Share a report with tokens and private information removed. [External verification](RELEASING.en.md#external-verification) · [Discussions](https://github.com/ZoriyAI/Robot-System/discussions)
