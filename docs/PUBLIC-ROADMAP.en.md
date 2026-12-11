# Release Audit and Tasks for Participants

[Русский](PUBLIC-ROADMAP.md) · [English documentation](README.en.md)

[Release Map](ROADMAP.en.md) · [Change History](../CHANGELOG.md) · [Beta Criteria](RELEASING.en.md) · [Installer and Workspace](STUDIO.en.md) · [Measurements](BENCHMARKS.en.md)

The audit accounts for an independent review by local Huihui and a check of the source code, artifacts, and live Codex scenarios. The workflow is designed for a visitor opening the repository for the first time who wants to quickly see a working result.

| Priority | Gap Being Closed | Measurable Result |
| --- | --- | --- |
| Ready for Beta | First launch and memory restoration | Public ZIP, installable ISO, and verification of two cold boots on each PR. |
| Ready for Beta | Publication of measurements | Time, tokens per second, RSS, loss, and quality from guest receipts in Markdown, JSON, and CSV. Conditions and sample size are specified separately. |
| Ready for Beta | Cancellation and launch requirements | Studio explains operation requirements and stops its own group of processes. |
| Ready for Beta | Capabilities visible on the first screen | The site leads to Studio, ISO, Skills/MCP, and the release map. In both README versions, grounded examples with commands and real output are available. |
| P1 | Studio convenience and skill handling | English and Russian interfaces, skill viewing and checking in the UI, the next version number, and a live call via MCP. |
| In beta | Journal recovery and task cancellation | Checks for interrupted writes, middle damage, and legacy disks. Task cancellation, independent snapshots, and virtual drive limits. |
| P1 | One scenario through MCP and Robot X | One ID from the skill call to checkpoint recovery after a cold boot. |
| P1 | Independent tutorial launch | Studio checks official Ubuntu. The next goal is a simplified offline package preparation on another machine. |
| P1 | Limited hypervisor and device compatibility | Native VMware Workstation launch, launch on a chosen motherboard, and confirmed work of specific sensors with a stop check. |
| P1 | No verified Studio installation on Windows/macOS | A separate artifact and a check on each host, or an explicit instruction to launch a Linux guest with a supported hypervisor. |
| P1 | Need for independent performance measurements | Repetitions on each configuration, median, and spread. Comparison with standard Ubuntu at the same CPU, core count, model, dataset, and RAM. |
| P1 | Public showcase needs first external reproductions | A reproducible launch report on another machine with configuration, screenshot, and JSON. Task forms and Discussions give visitors room for reports and questions. |
| P2 | For a live robot, skills, MCP, external tasks, and multimedia are needed | In Beta, tasks, MCP, and the virtual drive stop are checked. The next goal is independent scenarios for real devices, STT/TTS, video, and obstacle maps. |

For a first contribution, a translation of the interface to English, a screen check on another width, an independent repeat of one CPU run, and documentation of a native VMware launch are suitable. Specify the release version, hypervisor, RAM, and number of vCPUs. The public report should not contain tokens, local paths, journals with personal notes, or the names of your devices. [Contribution to the Project](../CONTRIBUTING.md) · [Discussions](https://github.com/ZoriyAI/Robot-System/discussions)
