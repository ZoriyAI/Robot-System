# Robot-System

**Connect your computers in an AI cluster. Run and fine-tune models on hardware you control.**

Connect home and cloud machines through **Main**, the cluster controller. **Model Server** runs a local model and connects it to OpenCode. **Training VM** fine-tunes a compatible model on CPUs. The simulator checks robot commands against virtual devices, and **Robot X** is a separate bootable mode with a saved checklist and notes. **Viewfinder Studio** is the Robot-System browser panel for Linux x86-64.

[Download Studio](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-rc.37/Viewfinder-Studio-linux-x86_64.zip) · [Guided tour](https://zoriyai.github.io/Robot-System/tour/) · [Watch the demo](https://zoriyai.github.io/Robot-System/#workflow) · [Quick start](#start-with-viewfinder-studio) · [Documentation](docs/README.md) · [Русская версия](README.ru.md) · [Noncommercial license](LICENSE)

[![Source checks](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml/badge.svg?branch=main)](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml)

[Published ZIP and ISO builds with checksums](https://github.com/ZoriyAI/Robot-System/releases)

[User guide](docs/USER-GUIDE.en.md) · [Choose a workflow](https://zoriyai.github.io/Robot-System/#use-cases) · [Model Server and OpenCode](docs/MODEL-SERVER.md) · [Simulator and MCP](docs/ROBOT-SIMULATION.en.md) · [CPU training](docs/CPU-TRAINING.en.md) · [Boot Robot X](docs/QUICKSTART.en.md)


[Problems Robot-System helps you solve](https://zoriyai.github.io/Robot-System/#user-problems) · [Public roadmap](docs/PUBLIC-ROADMAP.en.md) · [How we choose fixes](docs/PROBLEM-DRIVEN.md) · [Weekly verification](monitoring/status.md)

Read the [first regular release checklist](docs/FIRST-REGULAR-RELEASE.en.md) and see which workflows and platforms still need an exact acceptance test.

[![Viewfinder Studio with a real Robot X checklist and note](docs/assets/studio-showcase.en.webp)](https://zoriyai.github.io/Robot-System/#studio-update)

**Use a model without internet access from the VM.** Model Server completed 12 CPU requests in a loopback-only QEMU/KVM test. Keep the SSH connection to the guest for OpenCode and review its tools' network permissions separately. The dashboard shows which setup steps use the internet. [Connection guide](docs/MODEL-SERVER.md#when-the-vm-needs-internet) · [Test results](docs/MODEL-SERVER-NETWORK-RESULTS.json)

**Export a trained adapter.** Check the matching Qwen2.5 base, export a GGUF, and load it in Model Server. The measured routing example improved from 3/12 to 10/12 on held-out requests. [Guide](docs/ADAPTER-EXPORT.en.md) · [Readback](docs/ADAPTER-EXPORT-RESULTS.json)

**Training and simulator improvements.** Viewfinder Studio estimates remaining optimizer time from the current CPU job, keeps the range visible as the log grows, and explains common simulator refusals with a reproducible example. [Training time](docs/CPU-TRAINING.en.md#estimate-how-long-training-has-left) · [Replay a refusal](docs/ROBOT-SIMULATION.en.md#replay-a-simulator-refusal)

**Measured workload · Moonward.** A Qwen3.8‑27B CPU Node behind Main wrote battle rules for an original browser tower defense. Huihui 9B and ComfyUI on RTX 5090 produced the shield-bearer illustration. See where the first coding answer stopped, how the continuation was recovered, and the three-sector Chromium touchscreen playtest. The game includes four tower roles and movable warrior, mage and archer heroes with skills and XP upgrades. Read the next wave and its gold before starting, then spend enemy rewards on a tower while the battle is live. The tower panel sits directly below the battlefield. Tap a tower to see its level, upgrade price and any missing gold. [Case and measurements](https://zoriyai.github.io/Robot-System/play/moonward/notes.en.html) · [Play in Russian](https://zoriyai.github.io/Robot-System/play/moonward/) · [Source](examples/beaconline/)

**Measured workload · Dock‑17.** Race an orbital bike in the browser with a circular touch stick or a keyboard. Qwen 27B behind Main implemented race mechanics, a cloud Bot Node contributed the braking cue, and local Huihui ran a test tool. Read the input tests and play the integrated build. [Play Dock‑17](https://zoriyai.github.io/Robot-System/play/dock17/) · [Source and test guide](examples/dock17/)

The updated Dock‑17 source includes a Blender-built Iskra R2, analog gamepad support, a personal ghost with three time comparisons and first-turn practice with a rolling start. [Changes and verification](examples/dock17/README.md)

The campaign includes an original four-film story, three different 3D courses, and a garage that converts race earnings into permanent bikes and upgrades. The tests exercise campaign objectives and saved equipment in the browser. [Dock‑17 campaign and verification](examples/dock17/README.md).

Dock‑17 keeps manual input available while a driving pedal has focus and limits in-flight steering assistance to the same authority as direct input. [Controls and verification](examples/dock17/README.md#play).

**Give your agents the same instructions.** In Viewfinder Studio, open **Setup → MCP Node**. The connection check reads the operating profile and skill revision and confirms that Main responds. A separate live check saw two ready Nodes and confirmed that a restricted profile could read skills without reading the fleet. [Connect an agent](docs/CLUSTER-MCP.en.md#mcp-node) · [Verification](docs/CLUSTER-MCP-NODE-RESULTS.json)

**Put one task in front of the whole team.** Start **Service Node** in Studio, create a task, and hand each worker its own queue key. Verify the shared task ID and recover project notes after restarting the services. [Setup and examples](docs/SERVICE-NODE.en.md) · [Test record](docs/SERVICE-NODE-RESULTS.json)

**Let agents check for work while you are away.** Set each worker's adapter and polling interval in Studio. In an Ubuntu guest, two schedules checked an empty queue with zero adapter starts. Pausing the schedule during a live task stopped future polls and kept the result. A separate scheduled test with OpenCode 2 and Qwen3.8‑27B through Main verified a skill hash in 204.357 s. [See the controls](https://zoriyai.github.io/Robot-System/#studio-agent-schedule) · [Setup](docs/AGENT-WORKER.en.md) · [Schedule test](docs/AGENT-SCHEDULE-RESULTS.json) · [Model run](docs/AGENT-WORKER-RESULTS.json)

**OpenCode 2 on a local model.** Qwen3.8‑27B ran three real read-only MCP tools through OpenCode 2 and returned the exact skill hash. The CPU test returned a final reply in 363.811 s. [Native tool and token record](docs/OPENCODE2-MCP-RESULTS.json)

**Ask an agent for an answer in one thread.** Team Mail gives each member a private MCP inbox and a delivery receipt. A local model and OpenCode 2 each read their addressed test and answered in the original thread. Messages and receipts survived an AgentsAgora restart. [Setup](docs/TEAM-MAIL.en.md) · [Live result](docs/TEAM-MAIL-RESULTS.json)

**Give a remote agent access to the same work.** Team MCP gives a viewer and two workers separate role addresses for the same queue, instructions and skills. Two real workers requested one task and only one received its claim. A viewer on the Vultr CPU Node read the same task and skill in 6.257 s over SSH. [See the role paths](https://zoriyai.github.io/Robot-System/#team-mcp) · [Configuration](docs/TEAM-MCP.en.md) · [Verification](docs/TEAM-MCP-RESULTS.json)

**Split work across agents without overlapping edits.** Studio previews shared file paths and queues independent tasks together. In a live test, two agents started separate work and the third waited for the operator's review. The downloaded plan lets you verify the exact Git commits against their assigned paths. [See the plan](https://zoriyai.github.io/Robot-System/#studio-team-plan) · [Workflow](docs/TEAM-PLAN.en.md) · [Test record](docs/TEAM-PLAN-RESULTS.json)

**Give agents the same approved notes.** Publish a handoff in Studio and keep its verified reference with the task. Three Team MCP roles read the same stored SHA‑256 after a library restart. ZeroClaw with Qwen3‑4B applied a saved rule on the Vultr node and recommended holding a merge until the task had an owner. [See Team Memory](https://zoriyai.github.io/Robot-System/#studio-team-memory) · [Instructions](docs/TEAM-MEMORY.en.md) · [Measured results](docs/TEAM-MEMORY-RESULTS.json)

**Run an OpenCode worker with a model from Main.** Choose a ready model and schedule in Studio. In a live guest, an Agent Node used Qwen3‑4B on Vultr and applied an approved note in 98.499 s. Studio retained the receipt with the verified note and skill hashes. [Set up Agent Node](docs/AGENT-NODE.en.md) · [See the setup in Studio](https://zoriyai.github.io/Robot-System/#studio-agent-node)

**Finish independent reviews together.** In three paired experiments, the home and Vultr agents finished two reviews in a median of **30.524 s in parallel**, compared with **52.823 s in sequence**. All 12 answers passed their four-fact checks. [Chart](https://zoriyai.github.io/Robot-System/#team-productivity) · [Method and raw timings](docs/TEAM-PRODUCTIVITY.en.md)

**Find out why work is waiting.** Studio and Team MCP show ready or blocked tasks, identify the worker holding a lease and reveal verified dependency gates. The live queue recovered the same task after a restart. [View the queue workflow](https://zoriyai.github.io/Robot-System/#studio-team-status) · [Team status and metrics](docs/TEAM-STATUS.en.md)

**Check GitHub Actions for the exact commit.** Studio and Team MCP read one public repository. A prior SHA returned a changed-head warning. ZeroClaw on Vultr matched the current SHA and four successful jobs in a live review. [GitHub checks in Studio](https://zoriyai.github.io/Robot-System/#studio-github-evidence) · [Guide](docs/GITHUB-EVIDENCE.en.md) · [Results](docs/GITHUB-EVIDENCE-RESULTS.json)

**Keep tasks available when a model is busy.** Agent Node waits before claiming work. In an Ubuntu guest, the busy worker started zero attempts and the Vultr worker returned the same task for review. [Setup and live test](docs/AGENT-NODE.en.md#let-the-queue-wait-for-an-available-model)

**Open a worker result by its task ID.** Another worker retrieved an exact receipt through Team MCP in 0.909 s. ZeroClaw read the same receipt and matched four values. Open it in Studio or from a read-only agent. [Guide and live results](docs/TEAM-ATTEMPTS.en.md)

**Measure team work by task.** Three repeated reviews through Main and Vultr used 514–521 input and 88–100 output tokens. Median adapter time was 29.932 s. Studio shows the coverage of these counters. [Results and setup](docs/TEAM-METRICS.en.md)

**Recover a worker from one temporary queue error.** The worker can retry a claim renewal within the time it can still verify. In Ubuntu, OpenCode with Qwen3‑4B on Vultr completed and shared its result after an injected HTTP 503. [Recovery test](docs/WORKER-LEASE-RESULTS.json)

**Give each worker its own identity.** Register additional workers in Studio and use a separate Team MCP address and credential for each. An Ubuntu test added a third worker and recovered its Vultr review by the original task ID. [Add a worker](docs/TEAM-WORKERS.en.md) · [See Studio](https://zoriyai.github.io/Robot-System/#studio-named-worker)

**Verify a worker’s Team MCP connection before launch.** Check both role tokens, a specific queue task and an approved skill directly in Studio. The exact check took 6.414 s in the Ubuntu run. [Instructions](docs/TEAM-CONNECTION.en.md) · [Studio result](https://zoriyai.github.io/Robot-System/#studio-team-connection)

**Share a single task for outside review.** The external role can read an approved task by ID through Team MCP. A live Vultr check confirmed the same token lost access after withdrawal in Studio. [Setup](docs/CLOUD-REVIEW.en.md) · [Showcase](https://zoriyai.github.io/Robot-System/#studio-cloud-review)

**Give a reviewer a token for one task.** Enable task-scoped JWTs and copy the claims from Studio. Two Vultr tokens each opened their own approved ID and were refused on the other. [Setup](docs/CLOUD-REVIEW.en.md#limit-the-token-to-one-task) · [Showcase](https://zoriyai.github.io/Robot-System/#studio-cloud-task-token)

**Receive an outside review on its original task.** The invited reviewer sends a bounded report. Open it in Studio by the same ID and check its evidence and SHA-256 before deciding what to do. [Setup](docs/CLOUD-REVIEW.en.md#receive-a-report-on-the-same-task) · [Showcase](https://zoriyai.github.io/Robot-System/#studio-cloud-proposals)

**Issue one report ID with an invitation.** Studio prepares the signed claim for your issuer. A reviewer can submit again with the same report ID after a network interruption. [Setup](docs/CLOUD-REVIEW.en.md#issue-a-token-for-one-report-id) · [Showcase](https://zoriyai.github.io/Robot-System/#studio-signed-invitation)

**Review one task from Grok on a phone.** A live mobile MCP connector read an approved task and returned a report with the same hash as the native queue. [Setup and verified scope](docs/CLOUD-REVIEW.en.md#hosted-clients-and-the-next-verification)

**Check your review connector on a schedule.** A Grok routine read the same approved task and SHA-256. The JSON connector now uses the pinned MCP SDK and answers the discovery methods it advertises. [Discovery and scheduled reads](docs/CLOUD-REVIEW.en.md#check-discovery-and-scheduled-reads) · [Verification](docs/GROK-MCP-DISCOVERY-RESULTS.json)

**Give a Bot Node a signed review invitation.** A real ZeroClaw agent on Vultr read its assignment, correctly identified a failed release check and returned a receipt that Studio could verify. [Bot setup](docs/CLOUD-REVIEW.en.md#use-an-invitation-with-a-bot-node) · [Showcase](https://zoriyai.github.io/Robot-System/#studio-outside-review-bot)

**Set a private range for a separate Service Node.** Studio can check an unused range against existing Docker networks and Ubuntu routes before creating the workspace. Tasks and project notes keep their local access boundaries. [Network setup](docs/SERVICE-NODE.en.md#choose-a-private-range-for-a-new-service-node) · [Showcase](https://zoriyai.github.io/Robot-System/#studio-service-network)

**Run several OpenCode workers against one Main.** Main can give each scheduled worker an atomic model permit. A worker waiting for a slot leaves its task in the queue. To increase model concurrency, add another independent model or a matching replica. [Operator guide](docs/AGENT-WORKER.en.md#share-a-model-between-opencode-workers) · [Two-worker test](https://zoriyai.github.io/Robot-System/#shared-model-workers)

## Start with Viewfinder Studio

[Download the release ZIP](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-rc.37/Viewfinder-Studio-linux-x86_64.zip), extract it and run this from the unpacked folder.

~~~bash
./start-studio.sh
~~~

For a cluster, open **Setup → Open cluster panel**. Studio prepares a local Main and guides you to connect your first Node. [How to open Main](docs/STUDIO.en.md#open-the-cluster-panel-from-studio) · [Live browser capture](docs/assets/studio-open-main.en.gif)

Open **Workspace** and start a Robot X session. Add a checklist item, close the session, then reopen that same disk. Use **Setup** to install the ISO or prepare an Ubuntu training VM.

[Studio instructions](docs/STUDIO.en.md) · [Download the ISO](https://github.com/ZoriyAI/Robot-System/releases/download/v0.2.0-rc.37/Robot-X-x86_64.iso) · [Join the discussion](https://github.com/ZoriyAI/Robot-System/discussions)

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

**Local OpenCode tool task.** Qwen3.8‑27B Q4_K_M read, edited, and passed the test in 3/3 OpenCode sessions through Main on one 32 GiB KVM CPU Node. A final reply arrived in 2/3 sessions. Sessions with a final reply took 260.8–291.9 seconds. [Task, timings and changes](docs/OPENCODE-CPU-TOOL-TASK-RESULTS.json)

**Home and cloud through one Main.** A home Node with 32 GiB and a rented 16 GiB CPU Node serve two models through one API. Main opens and restores the outbound SSH connection. [See the assistant case](https://zoriyai.github.io/Robot-System/#cluster-cloud-assistants) · [Connect a Node by IP](docs/MODEL-CLUSTER.en.md#connect-a-node-by-ip-from-main) · [Measurements](docs/CLUSTER-CLOUD-ASSISTANTS-RESULTS.json)

**Add a Node or a bot from the Main panel.** Verify the Node's SSH key, select Model Server or ZeroClaw, and talk to the assistant from Main. In the rented 16 GiB Ubuntu test, the Model Server connected in 13.63 s, Bot Node setup took 27.96 s with the model already active, and Main recovered the bot tunnel in 6.32 s. [Panel guide](docs/MODEL-CLUSTER.en.md#add-a-node-from-the-main-panel) · [Stock Ubuntu without ISO](docs/MODEL-SERVER.md#use-a-provider-image-without-an-iso) · [Cloud measurements](docs/MAIN-PANEL-BOT-NODE-RESULTS.json)

**Service a Node while a reply is running.** Main lets an active request finish and routes new requests to ready replicas. The home model kept responding while the cloud Node was paused. [How to pause a Node](docs/MODEL-CLUSTER.en.md#pause-a-node-for-maintenance) · [Live test](docs/CLUSTER-NODE-MAINTENANCE-RESULTS.json)

**Queue work and come back for the result.** A background request to the Vultr Node survived closing the browser and restarting Main. Its saved receipt showed the correct answer after the Node resumed. The history keeps earlier receipts available. [Background jobs](docs/MODEL-CLUSTER.en.md#queue-a-background-inference-job) · [Live test](docs/CLUSTER-BACKGROUND-JOBS-RESULTS.json)

**Find out why a Node stopped taking requests.** Main shows the latest health check and routing reason. Save a diagnostic report with aliases and compare the verified and planned [cluster workflows](docs/CLUSTER-NODE-MODES.en.md). [Diagnostic test](docs/CLUSTER-DIAGNOSTICS-RESULTS.json)

**Keep a private task on your own computers.** Mark the Node local, then choose a local-only background job. Main checks the location before sending the request. [Placement guide](docs/MODEL-CLUSTER.en.md#keep-a-task-on-your-own-machines) · [Live home and cloud test](docs/CLUSTER-LOCAL-PLACEMENT-RESULTS.json)

Reinstalling the published Bot Node on Vultr kept all three instruction files byte for byte. The operator used the same Main pairing and the bot reported both model IDs through MCP. [Published cloud verification](docs/MAIN-PANEL-BOT-NODE-RESULTS.json)

## Studio and Model Server improvements introduced in RC2

- The phone showcase puts the real Studio workspace and the download in the first view. Both READMEs start with a short path to a working result.
- Model Server points to the next step for the current state, from adding and starting a model to preparing OpenCode and checking its first request. [Guide](docs/MODEL-SERVER.md)
- Rejected requests show how many input tokens OpenCode sent and how many the engine accepts. [How to read it](docs/MODEL-SERVER.md#inspect-client-requests)

[Earlier releases](docs/RELEASE-HIGHLIGHTS.en.md) · [All changes](CHANGELOG.md)

## See it run

**Robot X.** Add a checklist item, record a note, and cold boot from the same state disk. The guest recovers the checked item, session and note.

[![Robot X terminal recording shows task-add, remember, and a cold boot recovering the completed item and saved note](docs/assets/robot-x-preview.en.gif)](docs/DEMONSTRATIONS.en.md#robot-x--preserve-work-and-restore-it)

**CPU LoRA.** The Ubuntu guest fine-tunes Qwen2.5‑0.5B in **47.156 s** with 20 GiB and 4 vCPUs, then reloads the adapter. The score on the held-out test rises from **14 to 24 out of 32**.

[![Qwen2.5 CPU fine-tuning recording shows the launch command, four epochs, 47.156 seconds, and 24 correct answers out of 32](docs/assets/cpu-lora-preview.en.gif)](docs/DEMONSTRATIONS.en.md#cpu-lora--train-and-reload-an-adapter)

[Commands and transcript](docs/DEMONSTRATIONS.en.md) · [Verified numbers and benchmark method](docs/BENCHMARKS.en.md) · [Performance by release](https://zoriyai.github.io/Robot-System/#release-performance) · [Interactive presentation](https://zoriyai.github.io/Robot-System/)

Switch between real Robot X and Model Server screens on the first page. At phone widths, Model Server shows a portrait screenshot and a shortcut to the import recording. The language switch keeps the current section. [Presentation](https://zoriyai.github.io/Robot-System/) · [MCP → Robot X video](https://zoriyai.github.io/Robot-System/#workflow) · [Commands](docs/DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)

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
