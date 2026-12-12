# Robot-System

**Run language models on CPUs. Test robot software before connecting hardware.**

Use **Model Server** to connect your OpenCode client to a model on an Ubuntu VM. Use **Training VM** to adapt a compatible model on CPUs and check its results. Test commands against simulated robot devices, or boot **Robot X** and recover its checklist and notes from disk. **Viewfinder Studio** provides browser-based setup for Linux x86-64. Each workflow runs in its own VM.

[Download Studio](https://github.com/ZoriyAI/Robot-System/releases/tag/v0.2.0-rc.1) · [Watch the demo](https://zoriyai.github.io/Robot-System/#workflow) · [Quick start](#start-with-viewfinder-studio) · [Documentation](docs/README.md) · [Русская версия](README.ru.md) · [Noncommercial license](LICENSE)

[![Source checks](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml/badge.svg?branch=main)](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml)

[User guide](docs/USER-GUIDE.en.md) · [Choose a workflow](https://zoriyai.github.io/Robot-System/#use-cases) · [Model Server and OpenCode](docs/MODEL-SERVER.md) · [Simulator and MCP](docs/ROBOT-SIMULATION.en.md) · [CPU training](docs/CPU-TRAINING.en.md) · [Boot Robot X](docs/QUICKSTART.en.md)


[Problems Robot-System helps you solve](https://zoriyai.github.io/Robot-System/#user-problems) · [Public roadmap](docs/PUBLIC-ROADMAP.en.md) · [How we choose fixes](docs/PROBLEM-DRIVEN.md) · [Weekly verification](monitoring/status.md)

## What’s new in Release Candidate 1

Scope of this candidate: Linux x86-64 with QEMU/KVM or TCG, Robot X boot and cold recovery, Viewfinder Studio, the simulated device API, CPU training, and Model Server with manually attached nodes. Native VMware, cloud nodes, and physical robot hardware are separate validation tracks.

- **Find all 16 demonstrations in English.** Start the cluster animation right on the showcase or open its GIF. The directory also covers OpenCode, Model Server setup, CPU training, recovery and the parallel agent run. [Cluster animation](https://zoriyai.github.io/Robot-System/#cluster-flow) · [All GIFs](https://zoriyai.github.io/Robot-System/#demo-gifs)
- **Let OpenCode inspect Main.** The read-only MCP reports ready Nodes and context windows and explains a model placement plan. The bundled OpenCode skill shows when to call each tool. [Setup and skill](docs/CLUSTER-MCP.en.md)
- **Deploy a model from Main to a real Node.** One 32 GiB Ubuntu/KVM guest received Qwen3.8 27B Q4_K_M in 73.72 seconds and activated it in 15.08 seconds. A later deployment reused the matching file with zero bytes transferred. [Setup and live GIF](docs/CLUSTER-QUICKSTART.en.md) · [Recorded results](docs/CLUSTER-NODE32-RESULTS.json)
- Prepare separate Workstation guests on NAT with static IPv4, gateway and DNS defined during first boot. Bridged networking is also available. A Workstation boot and guest internet access still need verification. [Setup and checks](docs/MODEL-CLUSTER.en.md#prepare-workstation-guests)
- Connect OpenCode to explicitly attached replicas through one authenticated loopback address. A live check routed three streamed completions to two llama.cpp processes and kept serving after one exited. [Gateway setup and evidence](docs/MODEL-CLUSTER.en.md#connect-ready-replicas)

## What’s new in Preview 36

- **Model Server cluster development.** Preview node placement, synchronize a GGUF package between local datastores, and verify an image of the custom storage volume. The design covers central management, one OpenCode endpoint, routing and role migration. [Showcase](https://zoriyai.github.io/Robot-System/#model-cluster) · [Architecture and checks](docs/MODEL-CLUSTER.en.md)
- **Flint 1.1 completed one previously unanswered SQL task.** In a 64 GiB KVM guest with six pinned vCPUs and llama.cpp b13171, Flint Q8_0 passed all three SQLite checks in 142.44 seconds with a 1,024-token reasoning budget and a 4,096-token output cap. [Method](docs/CPU-LARGE-MODELS.en.md) · [Recorded result](docs/LARGE-CPU-MODEL-FOLLOWUP-RESULTS.json)

## What’s new in Preview 35

- **Qwen3.8‑27B with MTP on CPUs.** In the follow-up with 64 GiB, median generation rose from 1.34 to 2.70 tokens/s and passed the same 9 of 13 checks. Flint 1.1 produced visible text on 1 of 3 requests and passed 6 of 13 checks at the 4,096-token cap. [Charts, time to first text, and settings](https://zoriyai.github.io/Robot-System/#large-cpu-followups)
- **Output budgets in Model Server.** The dashboard identifies streams that ran out of tokens before a reply. Choose the output budget before exporting to OpenCode. Actual OpenCode 1.19.0 sent both tested limits, 1,024 and 4,096. [Instructions](docs/MODEL-SERVER.md#inspect-client-requests)

- **Two requests on a shared timeline.** The replay shows time to visible text and checks passed from the two recorded runs. [SQL replay](https://zoriyai.github.io/Robot-System/#cpu-model-sql-replay) · [GIF](https://zoriyai.github.io/Robot-System/cpu-model-sql-replay.en.gif)

## What’s new in Preview 34

- **Two Q8_0 models on CPUs in 64 GiB virtual machines.** Qwen3.8‑27B passed 9 of 13 checks. Flint 1.1 generated faster and reached the 480-token limit without a visible answer on all three tasks. [Charts and conditions](https://zoriyai.github.io/Robot-System/#large-cpu-models) · [Reproduce the tests](docs/CPU-LARGE-MODELS.en.md)

## What’s new in Preview 33

- **Find out why an MCP client cannot discover simulator tools.** The CLI checks the Python dependency, configuration files, stdio handshake, discovered tools and a read-only simulator request. Eight cases passed. [Command and verification](docs/ROBOT-AGENTS.en.md#diagnose-a-connection-that-cannot-list-tools)
- **Compare native and KVM CPU training.** Five matching Qwen2.5‑0.5B pairs produced identical adapters. Median optimizer time was 43.92 s on the host and 47.30 s in the guest. [Chart and conditions](https://zoriyai.github.io/Robot-System/#cpu-training-native-kvm)

## What’s new in Preview 32

- **Find a smaller context before downloading the model.** With a 23 GiB test budget, the dashboard suggested 19,456 tokens for Qwen3‑30B‑A3B Q4 with F16 cache. The estimate was 22.93 GiB. [Dashboard and conditions](https://zoriyai.github.io/Robot-System/#model-fit-context)
- **Compare 1.5B CPU training settings.** Five matched pairs on 32 GiB showed median peak RSS of 10.22 versus 9.77 GiB. Processing two examples at a time took longer in four pairs. The matched answer counts stayed the same. [Charts and data](https://zoriyai.github.io/Robot-System/#cpu-lora-15b-comparison)

## What’s new in Preview 31
- **Prepare large instruction datasets with less Python memory.** Training VM indexes JSONL rows and reads selected examples in batches. During validation of 12,000 synthetic records, median peak Python allocations fell from **21.2 MiB to 1.5 MiB** across five alternating pairs. [Chart](https://zoriyai.github.io/Robot-System/#sft-corpus-memory) · [Guest and native training](docs/SFT-INDEXED-TRAINING-RESULTS.json) · [Method and data](docs/CPU-TRAINING.en.md#how-jsonl-is-read-during-training)
- **Send a first PR or investigate a failed GitHub check.** The contributor guide walks through a separate worktree, the exact Actions attempt, and reversing a merged change through a new PR. [First contribution](CONTRIBUTING.md#first-pull-request)
- **Use a Studio skill from MCP.** An external MCP client submitted the camera skill r2 with the same task ID as Studio and received its saved result. [How to use the same queue](docs/ROBOT-AGENTS.en.md#mcp-for-a-model-or-external-agent)
- **Watch Robot X reopen the journal after a stalled write.** Two QEMU console replays show what VirtIO and AHCI report during the stall and which records return after restart. [Phone replay](https://zoriyai.github.io/Robot-System/#journal-write-replay)
- **Keep a draft when the guest cannot confirm a write.** Studio reports the error beside the form and keeps your text until the guest confirms the save. [Live before and after](docs/STUDIO-JOURNAL-WRITE-RESULTS.json)
- **See how long Ubuntu starts on GitHub’s runners.** Ten TCG guests reached readiness in **113.58–151.46 s**. Eight of the receipts also recorded the subsequent API or MCP workflow verdict. [Hosted timings](docs/UBUNTU-HOSTED-STARTUP-FOLLOWUP-RESULTS.json)

## What’s new in Preview 30

- **Check a large Hugging Face model before downloading it.** Model Server shows disk space and RAM separately for the selected GGUF. In a live preflight, Qwen3‑30B‑A3B Q4 at 32,768 tokens was estimated at **24.1 GiB with F16** and **22.7 GiB with Q8**. The dashboard includes a general context allowance for models whose header cannot provide a supported cache layout. [Phone view and chart](https://zoriyai.github.io/Robot-System/#model-hub-capacity) · [Import guide](docs/MODEL-SERVER.md#compare-memory-before-downloading)

## What’s new in Preview 29

- **Recover the Robot X journal after disk errors.** Across 36 QEMU boots on VirtIO and AHCI, Robot X recovered an interrupted final entry, preserved a disk with damage in the middle, and retained a previous note after a stalled write. The report shows when an older disk needs a migrated copy. [Recovery results](https://zoriyai.github.io/Robot-System/#robot-x-journal-backends) · [Reproduce the four combinations](docs/ARCHITECTURE.en.md#console-error-policy-and-journal-recovery)

## What’s new in Preview 28

- **Trace your download back to its source.** The Git tag triggers assembly of the Studio ZIP, bootable Robot X ISO, SBOM and checksums. GitHub Actions opens the archived Studio and cold-reopens the same Robot X disk under QEMU/TCG before publishing. The receipt records the exact source commit. [Release files and verification](https://zoriyai.github.io/Robot-System/#release-inventory) · [Rebuild from the tag](docs/RELEASING.en.md#rebuild-and-verify-a-tagged-release)

## What’s new in Preview 27

- **Use the OVMF package available for your Linux distribution.** Robot X, the simulator and CPU training booted with firmware from the signed Fedora 45 RPM on an Ubuntu host. The guide lists Fedora packages and links to the independent first-run report. [Fedora setup](docs/STUDIO.en.md#packages-for-fedora-45-x8664) · [Verification](docs/FEDORA-FIRMWARE-RESULTS.json)
- **See where a simulator check failed.** A ready Ubuntu guest could previously leave `startup.json` without the later error. The report now saves the overall result and phase. A deliberately mismatched reference confirmed the `check_contract` failure after a clean guest shutdown. [Read the report](docs/UBUNTU-STARTUP-PHASE-RESULTS.json) · [Fresh KVM and TCG timings](https://zoriyai.github.io/Robot-System/#ubuntu-startup)

## What’s new in Preview 26

- **Watch a live Model Server setup on your phone.** Follow a Qwen3‑4B launch from the library through the RAM check, settings and a scored request, then copy the OpenCode connection settings. [Watch the walkthrough](https://zoriyai.github.io/Robot-System/#model-server-panel) · [Verification data](docs/MODEL-SERVER-PANEL-RESULTS.json)
- **Compare long-prompt settings.** Qwen3‑4B returned 40/40 exact replies while testing four physical batch sizes. On the 86-record lookup, median time was 80.44 s at 512 and 77.92 s at 1,024, with overlapping ranges. The chart shows input processing and answer generation separately. [Chart](https://zoriyai.github.io/Robot-System/#model-prefill-microbatch) · [All samples](docs/MODEL-PREFILL-MICROBATCH-RESULTS.json)
- **Repeat training with a chosen seed.** Across five alternating pairs, Qwen2.5‑0.5B went from 66/200 to 139–154/200 on synthetic operator requests after adapter reload. Processing two examples at once reduced median peak memory from 3.94 to 3.74 GiB and raised optimizer time from 45.50 to 52.72 s. [Guide](docs/CPU-TRAINING.en.md#reproduce-training-and-check-200-requests) · [Charts](https://zoriyai.github.io/Robot-System/#intent-audit-results)
- **Help verify the first launch.** Ubuntu and Fedora testers can submit a short report after starting Studio and reopening a Robot X session. [First-run reporting](https://github.com/ZoriyAI/Robot-System/discussions/86)

## What’s new in Preview 25

- **Show only unfinished Robot X tasks.** Enter `checklist pending` in the console or use the filter in Studio. A QEMU/KVM test completed three tasks, reopened the same disk and kept the original IDs. [Phone view and example](https://zoriyai.github.io/Robot-System/#robot-x-pending) · [Test results](docs/ROBOT-X-PENDING-RESULTS.json)
- **Close the guest when Studio receives SIGTERM.** Studio now runs its cleanup handler, so its guest exits with the saved journal intact. Previously the signal could leave QEMU running. [Verification](docs/ROBOT-X-PENDING-RESULTS.json)

## What’s new in Preview 24

- **Watch how agents handle the same editing task.** Luna passed 10/10 checks in 55.60 s. Local OpenCode reached the time limit with the file unchanged. The recording shows tool activity and the report includes separate follow-up attempts. [Watch on a phone](https://zoriyai.github.io/Robot-System/#agent-comparison) · [Timings and scores](docs/AGENT-JOURNAL-REPLAY-RESULTS.json)
- **Measure a lower-memory CPU training approach.** Across three paired seeds, grouping examples by length lowered median process peak RSS from 6.00 to 5.09 GiB. Timings and accuracy varied across the runs, so the default stays with shuffling. [All six runs](docs/CPU-LENGTH-GROUPING-RESULTS.json)

## What’s new in Preview 23

- **Two clients can use one model.** Model Server serves one request and lets another wait up to 12 seconds. In the VM test, the second request waited 10.94 s and returned the exact JSON. The dashboard shows queue time separately and explains when a client should retry. [Guide](docs/MODEL-SERVER.md#when-a-client-waits-for-its-turn) · [Chart and dashboard](https://zoriyai.github.io/Robot-System/#model-client-queue)

## What’s new in Preview 22

- **Verify the software in a release.** The kit includes a CycloneDX inventory. The MCP and CPU LoRA installers can use SHA‑256 locks for Linux x86-64 and CPython 3.12. We verified 28 MCP wheels and 47 training wheels, ran an offline-installed MCP skill, and confirmed pip refuses a wheel with changed bytes. [Guide](docs/RELEASING.en.md#review-the-software-inventory) · [SBOM](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-preview.22/Robot-System.cdx.json)

## What’s new in Preview 21

- **Follow CPU LoRA as it runs.** Viewfinder Studio shows the active stage, optimizer steps, input tokens per second and saved checkpoints. An offline 20 GiB QEMU/KVM VM ran 24 steps and read 5,544 input tokens in **29.16 s**. The reloaded adapter scored **10/12** held-out answers, up from **3/12**. A separate run continued from step 8 and produced the same adapter SHA‑256. [Phone replay and report](https://zoriyai.github.io/Robot-System/#studio-training-live)

## What’s new in Preview 20

- **Choose a faster setting from your own measurements.** Model Server highlights the fastest median among comparable profiles with at least three exact results each. In a 32 GiB CPU VM, all six Qwen3‑4B JSON replies matched. Standard took **9.61 s**, N‑gram **5.73 s**. Use the button to fill the measured settings, then apply them. [Phone view and chart](https://zoriyai.github.io/Robot-System/#model-profile-comparison) · [CPU build and memory measurements](docs/MODEL-CPU-MEMORY-MODES.json)

## What’s new in Preview 19

- **Continue a model download after the connection drops.** Select the same Hugging Face revision again. Model Server shows how much is already on disk and downloads the remainder before checking the model and adding it to the library. In a real VM check, **96 MiB** of a Qwen3 0.6B download survived a dashboard restart and the completed SHA‑256 matched. [Phone demo](https://zoriyai.github.io/Robot-System/#model-download-resume) · [Instructions](docs/MODEL-SERVER.md#continue-a-download)

## What’s new in Preview 18

- **See how real client requests run.** After a request from OpenCode or another compatible app, the Model Server dashboard shows time to first text, total time and generation rate when available. An isolated OpenCode 1.19.0 task used its read tool and returned the expected result. The dashboard showed all three requests and exported their measurements in a single JSON file. [See the phone view](https://zoriyai.github.io/Robot-System/#model-client-traffic) · [Guide](docs/MODEL-SERVER.md#inspect-client-requests)

## What’s new in Preview 17

- **Run the simulator with KVM or TCG from Studio.** Choose hardware acceleration or CPU emulation in Tools or Skills. The panel shows when QEMU connects, Ubuntu starts and the guest reports readiness. A downloadable startup report preserves the last observed stage. A fresh KVM session was ready in **11.88 s** and a TCG check in **117.24 s**. [Showcase](https://zoriyai.github.io/Robot-System/#studio-simulator-startup) · [Reproduction and hosted results](docs/ROBOT-SIMULATION.en.md#when-the-simulator-is-still-starting)

## What’s new in Preview 16

- **Get the held-out results sooner after CPU LoRA.** Training VM checks answers in small batches. On a 32 GiB KVM guest, the answer-generation check went from **4.68 to 3.08 s** before LoRA and **3.24 to 1.99 s** after LoRA. The decoded answers were identical across the paired runs. A separate 20 GiB guest ran the new offline ISO, trained for 24 steps and reloaded the saved adapter. The held-out score went from **3/12 to 10/12**. [Graphs](https://zoriyai.github.io/Robot-System/#training-eval-results) · [Raw results](docs/SFT-BATCHED-EVAL-RESULTS.json)

## What’s new in Preview 15

- **Check RAM for an installed model before loading it.** Choose a model, context length and cache type. Model Server can calculate the context buffer from supported Qwen3 GGUF metadata. In six QEMU/KVM checks, the calculated size matched llama.cpp. On Qwen3‑4B with 32,768 tokens, the cache used **4.50 GiB with F16** and **2.39 GiB with Q8**. [Charts and dashboard](https://zoriyai.github.io/Robot-System/#model-kv-cache-results) · [Guide](docs/MODEL-SERVER.md#estimate-ram-before-loading)

## What’s new in Preview 14

- **Use the faster Qwen3‑4B weight layout on the tested CPU.** Model Server leaves repacking off automatically for the same GGUF on an i5‑13400F with four generation threads, four prompt threads and a 4096-token context. In the paired tests, repeated JSON fell from **10.83 to 9.31 s** and the registry lookup from **40.27 to 36.21 s**. All 40 answers matched. An additional model for token drafts was slower on this setup. [Charts](https://zoriyai.github.io/Robot-System/#model-repack-results) · [Settings and evidence](docs/MODEL-SERVER.md#compare-weight-repacking-at-4096-context)

## What’s new in Preview 13

- **Check the Robot X journal on QEMU SATA.** A separate q35 build saved and reopened its checklist, session and note in both KVM and TCG. It refused a disk with the wrong serial and a disk with an unrecognized header. Both rejected images stayed byte-for-byte identical. The release ISO uses VirtIO. [Showcase](https://zoriyai.github.io/Robot-System/#robot-x-sata-results) · [Reproduce the SATA lab](docs/ARCHITECTURE.en.md#qemu-sata-journal-experiment)

## What’s new in Preview 12

- **Measure when a follow-up reuses the prompt.** In a 32 GiB QEMU/KVM guest, Qwen3‑4B showed the first text after **31.69 s** for a new prompt and **0.57 s** for a follow-up with the same registry at the start. Complete responses took **36.15 s** and **5.07 s**. All ten answers passed, and generation was **8.38–8.83 tokens/s**. The dashboard saves elapsed time and reused tokens. [Charts and dashboard](https://zoriyai.github.io/Robot-System/#model-warm-prefix-results) · [How to repeat](docs/MODEL-SERVER.md#measure-a-follow-up-on-the-same-context) · [Raw measurements](docs/MODEL-WARM-PREFIX-RESULTS.json)

## What’s new in Preview 11

- **Pick your training files in the browser.** Viewfinder Studio accepts the training and held-out JSONL through a local file picker. It verifies the authenticated transfer into the project and builds the offline ISO from the selected files. A real browser run checked both inputs and the finished ISO byte for byte. [Walkthrough](docs/CPU-TRAINING.en.md#build-the-training-iso-in-studio) · [Verification](docs/STUDIO-TRAINING-FILE-RESULTS.json) · [Live screen](https://zoriyai.github.io/Robot-System/#studio-training-package)

## What’s new in Preview 10

- **Robot X can reopen its console once after an invalid instruction.** The kernel restarts the ring‑3 console and it reads the committed note and checklist from the same disk. The test verified that commands work after the restart and that a second invalid instruction stops the console. [KVM and TCG results](docs/ROBOT-X-CONSOLE-RECOVERY-RESULTS.json) · [Watch the actual test replay](https://zoriyai.github.io/Robot-System/#robot-x-console-recovery)

## What’s new in Preview 9

- **Build a training ISO in Viewfinder Studio.** Select your training and held-out JSONL files, a local Qwen2 snapshot and its CPU packages. Studio checks the datasets, builds a private offline ISO and lets you choose it again after a reload. [Instructions and prerequisites](docs/CPU-TRAINING.en.md#build-the-training-iso-in-studio)
- **A complete data-to-training run.** In the verified 20 GiB QEMU/KVM guest, the Studio-built ISO carried 24 training and 12 held-out examples. Qwen2.5‑0.5B‑Instruct improved from **3/12 to 10/12 exact answers**. The 24 optimizer steps took **30.479 seconds** of measured training time. [VM results](docs/TRAINING-STUDIO-PACKAGER-RESULTS.json) · [Showcase](https://zoriyai.github.io/Robot-System/#studio-training-package)

## What’s new in Preview 8

- **Tune CPU inference by workload.** Qwen3‑4B on a 32 GiB VM generated repeated JSON at **25.43 tokens/s** with N‑gram and F16, up from **13.57 tokens/s** with standard decoding. The complete task went from **9.26 to 5.84 s**. Standard decoding with F16 was faster on the long registry lookup and camera tool tests. All 48 reference checks passed. [Graphs](https://zoriyai.github.io/Robot-System/#cpu-preset-results) · [Method and all results](docs/MODEL-CPU-PRESET-RESULTS.json)
- **Keep and export your measurements.** The dashboard saves the last 24 built-in measurements on the VM disk. Compare the same model, context and task. The JSON export contains settings, timings and scores. [Dashboard walkthrough](docs/MODEL-SERVER.md#save-and-compare-measurements)

## What’s new in Preview 7

- **See the memory used by your running model.** Model Server shows its conservative launch estimate, current Linux service memory, peak, limit and swap. See both numbers before changing context or switching GGUFs. A 32 GiB QEMU/KVM run verified the counters directly for Qwen3‑0.6B and Qwen3‑4B, kept unchanged settings active, and checked that a model switch clears the previous readings. [How to read the panel](docs/MODEL-SERVER.md#read-live-memory) · [Live measurements](docs/MODEL-MEMORY-RESULTS.json) · [Showcase](https://zoriyai.github.io/Robot-System/#model-memory-results)

## What’s new in Preview 6

- **See where the Ubuntu simulator is waiting.** Startup now records the QEMU control socket, the guest's readiness message and fixed boot-stage labels. In ten fresh runs the guest reported ready after a median of **10.2 s in KVM** and **111.2 s in TCG**. All ten went on to pass the simulator API checks. [Chart](https://zoriyai.github.io/Robot-System/#ubuntu-startup) · [Troubleshooting](docs/ROBOT-SIMULATION.en.md#when-the-simulator-is-still-starting)
- **Share a small diagnostic report.** CI retains `startup.json` for both passing and failing runs that start QEMU. Use the same file from a local run to report which boot stage was reached. [Timing data](docs/UBUNTU-SIMULATOR-STARTUP.json) · [Open startup issue](https://github.com/ZoriyAI/Robot-System/issues/37)

## What’s new in Preview 5

- **Find your first useful result.** Choose one of four workflows, follow a short Studio setup, and watch Robot X recover a note after restart. Both guides have step-by-step setup and examples. [User guide](docs/USER-GUIDE.en.md) · [Live Studio tour](https://zoriyai.github.io/Robot-System/#first-launch)
- **Check the computer before starting a VM.** Studio explains whether KVM is missing, unavailable or denied. Save a host report and use the steps for that condition. Fresh Robot X checklists match Studio's language. [First-launch results](docs/STUDIO-FIRST-LAUNCH-RESULTS.json) · [Troubleshooting](docs/STUDIO.en.md#when-kvm-is-unavailable)
- **Report a task that blocked you.** The project asks for an observed outcome, the affected setup, and a small reproduction. [Report a user problem](https://github.com/ZoriyAI/Robot-System/issues/new?template=user-problem.yml) · [Public verification status](monitoring/status.md)

[![Actual Studio launch, checklist, and the note recovered after restarting a Robot X VM](docs/assets/studio-first-launch.en.gif)](docs/DEMONSTRATIONS.en.md#first-studio-launch-and-cold-reopen)

## What’s new in Preview 4

Robot X can acknowledge a journal append on a slow virtual disk after verifying its writes. Nine TCG boots check recovery and confirm that a stalled operation leaves the last committed work readable. This release includes the JSONL training, Ubuntu signature verification, and Model Server recovery tested in the Preview 3 draft. [Storage evidence](docs/ROBOT-X-STORAGE-RESULTS.json) · [Changes and fixes](CHANGELOG.md#020-preview4--2026-12-11)

## What’s new in preview.3

- **Fine-tune on your own examples in JSONL.** Provide separate training and held-out files, run on CPU, and resume from a checkpoint. With Qwen2.5‑0.5B‑Instruct, the published example went from 3 to 10 exact answers out of 12. Native and Ubuntu QEMU/KVM outputs matched. [Step-by-step guide](docs/CPU-TRAINING.en.md#fine-tune-on-your-own-instructions-and-answers) · [Charts](https://zoriyai.github.io/Robot-System/#own-corpus-results)
- **Keep the model that is already running.** Reapplying Model Server settings took a median of 4.8 ms, down from 1,411.4 ms in five alternating trials. A failed switch restored the previous model and its client connection. [Model Server guide](docs/MODEL-SERVER.md#keep-the-current-model-through-setting-changes) · [Measured results](docs/MODEL-ACTIVATION-RESULTS.json)
- **Verify Ubuntu before preparing a guest.** Studio checks Canonical's signature and the image hash. Its verified download also serves the simulator and Model Server. [Getting started](docs/QUICKSTART.en.md) · [Verification](docs/UBUNTU-IMAGE-RESULTS.json)

## What’s new in preview.2

- **Continue interrupted CPU LoRA training.** Studio and the CLI reopen the same VM disk and continue from a saved optimizer step. After a power cut at step 8, the Ubuntu guest reached step 32 with the same adapter and optimizer/RNG tensors as an uninterrupted run. [Resume a run](docs/CPU-TRAINING.en.md#resume-interrupted-cpu-lora-training) · [Verification](docs/LORA-RECOVERY-RESULTS.json)
- **Faster journal reads on the populated test disk.** With 96 tasks, median time to the Robot X console went from 984.7 to 914.5 ms. Standard checklist timings varied by operation. [Comparison and method](docs/BENCHMARKS.en.md#mirrored-journal-before-and-after) · [All repetitions](docs/ROBOT-X-PAIRED-RESPONSE.json)
- **A first-run guide for each workflow.** The phone-friendly showcase explains the problem each mode solves, what it needs, and how to check the result, in English and Russian. It includes a glossary, the live Studio recovery screen, and before-and-after graphs. [Explore the workflows](https://zoriyai.github.io/Robot-System/#use-cases) · [Changes and fixes](https://zoriyai.github.io/Robot-System/#latest-update)

## What’s new in preview.1

- **Viewfinder Studio in English and Russian.** Switch languages while a Robot X session is running. The open workspace and unsaved form inputs stay in place. [Studio guide](docs/STUDIO.en.md#language-and-skills)
- **Skills and retry.** Select or publish a version, run it in the Ubuntu simulator, and inspect the result. Retrying an eligible task keeps its old result and gives one new ID, even if the request is replayed. [Real QEMU/KVM run](docs/STUDIO-SKILLS-RESULTS.json) · [API](docs/ROBOT-AGENTS.en.md#task-queue-via-api)
- **External verification.** Collect the release checksum, platform, and observed outcome in a shareable JSON. The rented Ubuntu guide includes before-and-after Model Server reports and an SSH identity check. [Verification guide](docs/RELEASING.en.md#external-verification) · [Model Server checklist](docs/MODEL-SERVER.md#verify-on-a-rented-vm)

[Changes, fixes, and live captures](https://zoriyai.github.io/Robot-System/#latest-update) · [Robot X response measurements](docs/BENCHMARKS.en.md#robot-x-responsiveness) · [Changelog](CHANGELOG.md)

## What's new in beta.6

- **Add a GGUF model from the dashboard.** Pick a catalog entry, paste a public Hugging Face link, or upload a GGUF. The panel checks disk space and estimates the RAM needed for the selected context before import. [Import walkthrough](docs/MODEL-SERVER.md#store-and-activate-a-gguf)
- **Build a library while your current model runs.** The server pins the selected revision and verifies every GGUF part before adding it. Activate a model when you are ready, then export its OpenCode connection. [Mobile presentation](https://zoriyai.github.io/Robot-System/#model-server) · [Watch the live import](docs/assets/model-server-import-preview.en.gif)

### Earlier beta.5 changes

- **Run an offline model server.** Install Qwen3‑4B on a 32 GiB Ubuntu VM, choose a performance preset in Viewfinder, and use it from OpenCode over SSH. [Setup and panel walkthrough](docs/MODEL-SERVER.md)
- **Check tool calls before relying on an agent.** The dashboard shows whether a model reads the expected camera and uses the returned revision in the update. [Measurements](docs/MODEL-SERVER-DESIGN.md)
- **Watch the verified runs.** The refreshed demonstrations cover Robot X recovery, CPU LoRA, MCP, parallel agents and Model Server tuning. [Demonstrations](docs/DEMONSTRATIONS.en.md)

### Earlier beta.4 changes

- **Resume your checklist.** Robot X reports completed and total tasks, including after a cold boot from the same state disk. Studio shows the count in its Workspace. [Workspace guide](docs/STUDIO.en.md#first-run-improvements)
- **Faster setup checks.** Studio has separate Workspace, Installation, and Utilities entry points. Pick 20, 30, or 50 GiB or enter your own value. In Chromium, a single RAM edit now sends one preflight request, down from seven. [How to reproduce the checks](docs/STUDIO.en.md#first-run-improvements)
- **See the workflow on a phone.** The EN/RU showcase opens with a real Studio screenshot, direct downloads, and a [short MCP → Robot X recording](https://zoriyai.github.io/Robot-System/#workflow).

Studio can also launch and close Robot X from deeply nested installation folders. [First launch guide](docs/STUDIO.en.md#first-launch)

## What's new in beta.3

- **One task across Studio, MCP, and Robot X.** Studio verifies the virtual camera mode and saves the task ID and result. Robot X reads them back after a cold boot. [Workflow on the showcase](https://zoriyai.github.io/Robot-System/#workflow) · [Recording and receipt](docs/DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)
- **Journal recovery checks.** Seven real TCG boots cover interrupted writes, legacy migration, and repeated task completion after compaction. [Journal behavior and verification](docs/ARCHITECTURE.en.md#robot-x)
- **Reproducible device report.** CI boots Ubuntu and compares actual API responses with the published camera, workspace, and stop results. [Reproduction and device data](docs/ROBOT-SIMULATION.en.md#reproduce-api-validation)
- **Reviewed model operations.** Both language guides list the exact supported operations, and tests reject model-issued movement and stop commands. [Model operation policy](docs/ROBOT-AGENTS.en.md#model-operation-policy)

The project CI also checks the entire MCP workflow in TCG with a fixed action selection. GitHub Actions retains the JSON as `workflow-evidence`. [Run it from a checkout](docs/DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)

## See it run

**Robot X.** Add a checklist item, record a note, and cold boot from the same state disk. The guest recovers the checked item, session and note.

[![Robot X terminal recording shows task-add, remember, and a cold boot recovering the completed item and saved note](docs/assets/robot-x-preview.en.gif)](docs/DEMONSTRATIONS.en.md#robot-x--preserve-work-and-restore-it)

**CPU LoRA.** The Ubuntu guest fine-tunes Qwen2.5‑0.5B in **47.156 s** with 20 GiB and 4 vCPUs, then reloads the adapter. The score on the held-out test rises from **14 to 24 out of 32**.

[![Qwen2.5 CPU fine-tuning recording shows the launch command, four epochs, 47.156 seconds, and 24 correct answers out of 32](docs/assets/cpu-lora-preview.en.gif)](docs/DEMONSTRATIONS.en.md#cpu-lora--train-and-reload-an-adapter)

[Commands and transcript](docs/DEMONSTRATIONS.en.md) · [Verified numbers and benchmark method](docs/BENCHMARKS.en.md) · [Performance by release](https://zoriyai.github.io/Robot-System/#release-performance) · [Interactive presentation](https://zoriyai.github.io/Robot-System/)

Switch between real Robot X and Model Server screens on the first page. At phone widths, Model Server shows a portrait screenshot and a shortcut to the import recording. The language switch keeps the current section. [Presentation](https://zoriyai.github.io/Robot-System/) · [MCP → Robot X video](https://zoriyai.github.io/Robot-System/#workflow) · [Commands](docs/DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)

## What you can run

| Profile | Verified environment | What you can try |
| --- | --- | --- |
| **Robot X** | QEMU/UEFI over KVM or software TCG | A UEFI-booted kernel with a ring‑3 console. Add a checklist item or note, shut the VM down, and recover it from the same VirtIO state disk. |
| **Training VM** | Ubuntu guest on QEMU/KVM, CPU-only | An Ubuntu-based CPU-only LoRA lab. Choose RAM and vCPUs, fine-tune Qwen2.5 with the bundled examples or your JSONL, then reload the adapter and compare held-out accuracy. |
| **Robot simulation** | A separate Ubuntu guest on QEMU/KVM | A separate Ubuntu guest with a local-model bridge. The model selected a new virtual camera resolution, the API returned the applied value, and an out-of-bounds movement request was rejected. |
| **Model Server** | Ubuntu 24.04 on QEMU/KVM, 32 GiB and up | Build a GGUF library, run one model on the CPU, and connect OpenCode over SSH. [Model Server guide](docs/MODEL-SERVER.md) |

Robot-System is a **Linux/QEMU prerelease**. Each of the four profiles runs in a separate VM. Physical robot and VMware Workstation verification are open items. [Architecture](docs/ARCHITECTURE.en.md)

### CPU Model Server

Run the Model Server installation profile from Viewfinder Studio with a QEMU VM from 32 GiB. In beta.5 measurements on a 4-vCPU, 32 GiB VM, Qwen3‑4B generated **22.28 tokens/s** in the repeated JSON test with N‑gram decoding, up from **13.66 tokens/s**. All twelve replies matched. In the separate 64 GiB lab, Nemotron 3.5 Bolt 74B‑A9B reached 5.51 tokens/s on the short CPU test. [Installation and OpenCode](docs/MODEL-SERVER.md) · [Charts and Linux measurements](docs/MODEL-SERVER-DESIGN.md)

Codex Luna and OpenCode with a resident local GPU model each received the same camera-journal repair. The recorded run shows file reads, edits, and test results. Luna passed **10/10** independent checks, and the local OpenCode run passed **9/10**. [Watch the side-by-side GIF](docs/assets/model-agent-comparison.en.gif) · [Benchmark conditions and CPU result](docs/MODEL-SERVER-DESIGN.md#the-same-task-in-codex-luna-and-opencode)

## Start with Viewfinder Studio

[Download the release ZIP](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-preview.31/Viewfinder-Studio-linux-x86_64.zip), extract it and run this from the unpacked folder.

~~~bash
./start-studio.sh
~~~

Open **Workspace** and start a Robot X session. Add a checklist item, close the session, then reopen that same disk. Use **Setup** to install the ISO or prepare an Ubuntu training VM.

[![Viewfinder Studio with a live Robot X checklist, notes, and recovery](docs/assets/studio-workspace.png)](docs/STUDIO.en.md)

[Studio instructions](docs/STUDIO.en.md) · [Download the ISO](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-preview.31/Robot-X-x86_64.iso) · [Join the discussion](https://github.com/ZoriyAI/Robot-System/discussions)

### Checklist after a cold boot

The screenshot shows the counter after Studio reopened the same guest disk. [Studio guide and verification](docs/STUDIO.en.md#first-run-improvements) · [Updated showcase](https://zoriyai.github.io/Robot-System/#studio-update)

[![Studio reopened a Robot X disk and shows one of four tasks complete](docs/assets/studio-update.png)](https://zoriyai.github.io/Robot-System/#studio-update)

### Explore the boot interface

The presentation turns seven UART boot and recovery stages into screens you can explore. It supports keyboard navigation and reduced motion. [Open the boot screens](https://zoriyai.github.io/Robot-System/#boot)

[![Boot screen explorer with seven selectable stages and the journal recovery screen](docs/assets/boot-flow.en.png)](https://zoriyai.github.io/Robot-System/#boot)

## Run Robot X from the terminal

Use a Linux x86‑64 host with GCC, GNU binutils, QEMU/KVM and OVMF. The smoke test needs access to /dev/kvm. [Full prerequisites and expected output](docs/QUICKSTART.en.md)

~~~bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
python3 -B boot_kernel.py
~~~

The smoke test starts two guests and reads the same state disk back after a cold boot. For the interactive console use python3 -B boot_kernel.py --interactive. For Qwen LoRA, see [the guest setup and offline payload guide](docs/CPU-TRAINING.en.md).

## CPU-only benchmark

Four vCPUs, 32 training steps, 32 held-out intent examples. Timings cover training, while memory shows peak trainer RSS inside the guest. [Full numeric tables](docs/BENCHMARKS.en.md) · [CSV](docs/CPU-LORA.csv) · [JSON](docs/CPU-TRAINING-RESULTS.json)

| Model | VM RAM | Training time | Peak RSS | Held-out correct |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5‑0.5B | 20 GiB | 49.232 s | 3.34 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B | 30 GiB | 57.422 s | 3.28 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B | 50 GiB | 44.722 s | 3.26 GiB | 14 → 24 / 32 |
| Qwen2.5‑1.5B | 50 GiB | 147.575 s | 9.19 GiB | 10 → 26 / 32 |
| Qwen2.5‑0.5B (Studio repeats) | 20 GiB | 49.668–59.860 s | 3.27–3.57 GiB | 14 → 24 / 32 |
| Qwen2.5‑0.5B (beta dependencies) | 20 GiB | 47.155 s | 3.97 GiB | 14 → 24 / 32 |

Results are for this held-out task. The five alpha 0.5B runs saved identical adapters. The 20 GiB profile was repeated from Studio. Other configurations have one recorded run each.

## Explore or contribute

[Changelog](CHANGELOG.md) · [Release process](docs/RELEASING.en.md) · [External tasks and MCP](docs/ROBOT-AGENTS.en.md)

- [Start here](docs/README.md) for installation, architecture, the command reference, and laboratory guides.
- [Roadmap](docs/ROADMAP.en.md) for verified capabilities and open research. [Audit and first contributions](docs/PUBLIC-ROADMAP.en.md) lists prioritized gaps and ways to reproduce a run.
- [Issues](https://github.com/ZoriyAI/Robot-System/issues) for reproducible findings and feature proposals. [Contributing](CONTRIBUTING.md) explains how to attach guest evidence.
- If the experiments are useful to you, star the repository to follow the next release.

Project maintainer [ZoriyAI](https://github.com/ZoriyAI). The source is available under the [Robot-System Noncommercial Source License](LICENSE). Commercial and internal business use requires prior written permission. [Third-party notices](NOTICE.md)
