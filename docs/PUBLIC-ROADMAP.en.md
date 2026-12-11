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
| Verified in beta.6 | Model library import and capacity | Import a split public GGUF and a local file in a 32 GiB QEMU guest, then check all four file hashes after a cold boot. [Receipt](MODEL-IMPORT-RESULTS.json) |
| P1 | Model Server on a rented Ubuntu VM | Publish an external report covering SSH, available memory, model switching, OpenCode, and library recovery. [Verification checklist](MODEL-SERVER.md#verify-on-a-rented-vm) |
| P1 | Model Server through MCP | Call a simulator skill with a model served by Model Server, save the result in Robot X, and recover it after boot. |
| P1 | Interrupted-task recovery | Show the previous result, explain that the user is starting a fresh attempt, then carry forward the original inputs with a new request ID. A repeated click must not enqueue twice. |
| P1 | Studio languages and skills | Switch English and Russian without losing a filled form or the current guest view. Then add skill version browsing and validation with a live call via the existing queue. |
| P1 | Profile guest responsiveness | Measure boot-to-console and journal status with the same disk contents and fixed RAM, QEMU accelerator, and CPU allocation. Keep CPU training separate and publish the raw repetitions. |
| In beta | Journal recovery and task cancellation | Checks for interrupted writes, middle damage, and legacy disks. Task cancellation, independent snapshots, and virtual drive limits. |
| P1 | Independent tutorial launch | Studio checks official Ubuntu. The next goal is a simplified offline package preparation on another machine. |
| P1 | Limited hypervisor and device compatibility | Native VMware Workstation launch, launch on a chosen motherboard, and confirmed work of specific sensors with a stop check. |
| P1 | No verified Studio installation on Windows/macOS | A separate artifact and a check on each host, or an explicit instruction to launch a Linux guest with a supported hypervisor. |
| P1 | Need for independent performance measurements | Repetitions on each configuration, median, and spread. Comparison with standard Ubuntu at the same CPU, core count, model, dataset, and RAM. |
| P1 | Public showcase needs first external reproductions | A reproducible launch report on another machine with configuration, screenshot, and JSON. Task forms and Discussions give visitors room for reports and questions. |
| P2 | For a live robot, skills, MCP, external tasks, and multimedia are needed | In Beta, tasks, MCP, and the virtual drive stop are checked. The next goal is independent scenarios for real devices, STT/TTS, video, and obstacle maps. |

For a first contribution, a translation of the interface to English, a screen check on another width, an independent repeat of one CPU run, and documentation of a native VMware launch are suitable. Specify the release version, hypervisor, RAM, and number of vCPUs. The public report should not contain tokens, local paths, journals with personal notes, or the names of your devices. [Contribution to the Project](../CONTRIBUTING.md) · [Discussions](https://github.com/ZoriyAI/Robot-System/discussions)
