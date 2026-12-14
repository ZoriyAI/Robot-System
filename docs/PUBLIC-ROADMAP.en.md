# Public roadmap

[Русский](PUBLIC-ROADMAP.md) · [Choose a workflow](USER-GUIDE.en.md) · [How we choose fixes](PROBLEM-DRIVEN.md) · [Weekly status](../monitoring/status.md)

Robot-System publishes release candidates for Linux x86‑64 and QEMU. The current results describe actual guest runs and browser checks. The roadmap shows where an independent operator can help confirm a first run or reproduce a result.

## What you can reproduce now

[Main panel and Bot Node on stock Ubuntu](ROADMAP.en.md#main-panel-and-bot-node)

| Problem | Workflow and result | How to reproduce |
| --- | --- | --- |
| A home setup needs extra CPU capacity | One Main address serves both home and rented CPU Nodes. Main restored its outbound SSH channel after a deliberate disconnect. | [Connection guide](MODEL-CLUSTER.en.md#connect-a-node-by-ip-from-main) · [Evidence](CLUSTER-CLOUD-ASSISTANTS-RESULTS.json) |
| A machine cannot start a live guest | Studio distinguishes missing KVM, access denied, and a driver that fails the API query. Preparing Robot X disks and ISO works without KVM. | [Host diagnostics](STUDIO.en.md#when-kvm-is-unavailable) |
| I want an agent to pick up work when I step away | Studio starts and pauses two independent Linux worker schedules. In a live test, one task started one adapter and finished after the timer paused. | [Schedule guide](AGENT-WORKER.en.md#set-the-schedule-in-studio) · [Results](AGENT-SCHEDULE-RESULTS.json) |
| A colleague on another machine needs the same tasks, skills and instructions | Team MCP provides a separate role address. A real ZeroClaw bot on Vultr returned a task ID and skill hash over a protected SSH connection. | [Setup](TEAM-MCP.en.md) · [Verification](TEAM-MCP-RESULTS.json) |
| Three or more workers need separate access | Studio registers a named worker on the native queue. A third role shared an exact result after one of the earlier two released the task. | [Setup](TEAM-WORKERS.en.md) · [Real QEMU and Vultr results](TEAM-WORKERS-RESULTS.json) |
| A reachable gateway can still be missing a worker’s task | Studio verified both roles by exact task ID and read the published skill. It reported an expired token and unreadable task separately. | [Run the check](TEAM-CONNECTION.en.md) · [Four real scenarios](TEAM-CONNECTION-RESULTS.json) |
| Two OpenCode workers need the same model slot | Current Main can make the second worker wait with zero attempts. The original task ran after the slot became free. | [Setup](AGENT-WORKER.en.md#share-a-model-between-opencode-workers) · [Two QEMU guests](OPENCODE-SHARED-MODEL-RESULTS.json) |
| An invited agent needs to submit a review | The signed task and report ID limit what a reviewer can write. Vultr ZeroClaw returned a receipt that Studio could reread after withdrawal. | [Review](CLOUD-REVIEW.en.md) · [Native result](OUTSIDE-REVIEW-BOT-RESULTS.json) |
| An outside reviewer needs one assignment | Studio marks a single task for the private review route. A Vultr client read it and lost access after withdrawal. | [Setup](CLOUD-REVIEW.en.md) · [Verification](CLOUD-REVIEW-RESULTS.json) |
| Several agents change one repository and some assignments share files | Two independent assignments started in a single plan. The overlapping assignment could start once the operator reviewed the preceding change. | [Team Plan](TEAM-PLAN.en.md) · [Verification](TEAM-PLAN-RESULTS.json) |
| An agent needs the current approved decision when it joins a project | Studio published one team note. Three roles verified the same SHA‑256. A reader on Vultr recovered it after a restart. | [Team Memory](TEAM-MEMORY.en.md) · [Test record](TEAM-MEMORY-RESULTS.json) |
| I want a worker to use a model hosted on another node | Agent Node discovers ready models from Main and uses a role-specific queue connection. Studio sets each worker's schedule and shows its task receipts. | [Agent Node](AGENT-NODE.en.md) · [Live test](AGENT-NODE-RESULTS.json) |
| I want to know how much I gain from running two agents | Three paired tests measured a 42.21% reduction in the median time for two independent reviews. All 12 answers passed the checks. | [Results and conditions](TEAM-PRODUCTIVITY.en.md) |
| You need to know why a task is waiting | Studio and Team MCP read the current worker lease, dependency and gate. One worker acquired the task, the other was denied, and a restart recovered the same blocked ID. | [Status guide](TEAM-STATUS.en.md) · [Results](TEAM-STATUS-RESULTS.json) |
| The head changed while an agent was looking at earlier checks | Studio and Team MCP compare the current and expected SHA. A Vultr agent confirmed four jobs on the selected head. | [Check a commit](GITHUB-EVIDENCE.en.md) · [Real PR test](GITHUB-EVIDENCE-RESULTS.json) |
| A result stayed on another worker's disk | Studio and Team MCP open a bounded report by task ID. The exact receipt was recovered after the queue restarted. | [Open a shared receipt](TEAM-ATTEMPTS.en.md) · [Evidence](TEAM-ATTEMPTS-RESULTS.json) |
| Power off or slow storage interrupts saved work | Robot X restores committed records on cold boot. The fault matrix covers 36 QEMU boots on VirtIO and AHCI in KVM and TCG. | [Storage regression](ROBOT-X-JOURNAL-BACKENDS-RESULTS.json) · [Console replay](https://zoriyai.github.io/Robot-System/#journal-write-replay) |
| A slow connection or lost session interrupts fine-tuning | The JSONL workflow resumes on the same Ubuntu guest disk. A test stopped at step 8 and recovered identical adapter and optimizer/RNG output. | [Recovered training run](SFT-RESULTS.json) · [Guide](CPU-TRAINING.en.md#resume-interrupted-cpu-lora-training) |
| Switching a model can leave a coding client disconnected | The 32 GiB local KVM test recovered the previous model and its provider connection after a failed switch. The panel shows a launch estimate and live Linux memory counters for the active model. | [Switching test](MODEL-ACTIVATION-RESULTS.json) · [Model Server guide](MODEL-SERVER.md) |
| Two clients share one Model Server | One request can wait for up to 12 seconds. In the test the second completed and the third received 429. | [Guest and browser evidence](MODEL-CLIENT-QUEUE-RESULTS.json) |
| Robot commands need a repeatable first check | Ubuntu serves a virtual camera, drive, Skills and an MCP tool. A guest test verifies the camera result and a separate Robot X boot reads the same task ID. | [Commands and recording](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result) |
| A retry must preserve the original result | The simulated queue keeps the initial result and one linked retry ID. Studio shows both. | [QEMU and browser run](STUDIO-SKILLS-RESULTS.json) |
| An external client needs to run a skill published in Studio | Studio and the external MCP client resolved the same task ID to one saved camera result. | [Live shared queue verification](STUDIO-MCP-SHARED-QUEUE-RESULTS.json) |
| A large model may exceed the VM's disk or RAM | The panel reads bounded Hugging Face metadata and estimates disk and RAM separately. If the context estimate exceeds the current budget, it suggests a smaller value. | [Pre-download checks](MODEL-SERVER.md#compare-memory-before-downloading) |
| Which steps need internet access? | The panel explains the separate routes. In the installed guest, 12 CPU requests completed with loopback only. An explicit public import contacted the hub and delivery service. | [Guide](MODEL-SERVER.md#when-the-vm-needs-internet) · [Observed connections](MODEL-SERVER-NETWORK-RESULTS.json) |
| The engine generates tokens before any visible answer | The request history shows when generation reaches the limit before a reply. The dashboard exports the chosen budget to OpenCode. We verified the actual client requests. | [Verification and guide](MODEL-SERVER.md#inspect-client-requests) |
| A large JSONL dataset takes memory just to load | The row index reduced Python validation allocations from 21.2 MiB to 1.5 MiB in five paired tests with 12,000 synthetic rows. | [Method and limits](CPU-TRAINING.en.md#how-jsonl-is-read-during-training) |

## Work that still needs evidence

| Problem to close | Passing result | Where to follow |
| --- | --- | --- |
| Unclear first start on another computer | An independent reader finishes the Linux installation unaided and shares the release and outcome. Start with Ubuntu and Fedora. | [External verification](RELEASING.en.md#external-verification) |
| An occasional Ubuntu TCG start stalls in CI | Five local starts per accelerator passed. Ten subsequent TCG guests in GitHub Actions reached readiness, and eight reports include the later verdict. A failing hosted receipt would locate the original stall. | [Local runs](UBUNTU-STARTUP-PHASE-RESULTS.json) · [Hosted runs](UBUNTU-HOSTED-STARTUP-FOLLOWUP-RESULTS.json) · [#37](https://github.com/ZoriyAI/Robot-System/issues/37) |
| Model Server behavior on an independently rented VM | The operator verifies SSH, memory admission, switching, OpenCode and library recovery on the same VM. | [Provider verification](MODEL-SERVER.md#verify-on-a-rented-vm) |
| One center for nodes, models, and storage | Enroll two nodes, verify replica routing, datastore and all three move paths with one active center. | [#107](https://github.com/ZoriyAI/Robot-System/issues/107) · [Architecture](MODEL-CLUSTER.en.md) |
| The operator wants to know who is working or waiting | Match the native task ID, active lease and dependency across Studio and Team MCP. Distinguish tool failure and upstream downtime. | [#155](https://github.com/ZoriyAI/Robot-System/issues/155) |
| Native VMware or physical robot | Verify the VMX and cold reopen in VMware Workstation. Physical devices need a specific board, adapter and a separately verified stop protocol. | [#33](https://github.com/ZoriyAI/Robot-System/issues/33) · [Compatibility roadmap](ROADMAP.en.md#verification-on-separate-test-systems) |
| Users need a speed and memory estimate for their setup | Repeat each workload under matched hardware and settings. Keep sample sizes, failures, median, range and quality with the result. | [#22](https://github.com/ZoriyAI/Robot-System/issues/22) · [Benchmark guide](BENCHMARKS.en.md) |
| Model commands cross tool and device boundaries | Keep the simulator operation allowlist explicit. Extend verified kernel fault containment and device checks against documented user problems. | [#54](https://github.com/ZoriyAI/Robot-System/issues/54) · [Virtual operation policy](ROBOT-AGENTS.en.md#model-operation-policy) |

## Tasks from user problems

These tasks extend the verified workflows above. The two highest-priority first steps are to check memory headroom and finish an actual OpenCode edit.

| What blocks the user | What would confirm a fix | GitHub issue |
| --- | --- | --- |
| Will this GGUF and context fit? | Compare the preview estimate with a successful launch and observed guest memory. Show a lower-context option before loading an over-budget model. | [#93](https://github.com/ZoriyAI/Robot-System/issues/93) |
| Why did requests get slower after a settings change? | Compare the exact task, correctness, time to first text and generation speed. Suggest a matching measured profile when the evidence supports it. | [#94](https://github.com/ZoriyAI/Robot-System/issues/94) |
| Can my local model complete an edit in OpenCode? | Finish a small read, edit and test task in three fresh OpenCode sessions with a verified diff. | [#95](https://github.com/ZoriyAI/Robot-System/issues/95) |
| How much time is left for CPU training? | Viewfinder Studio shows a live range on a continuous and a resumed KVM run. Try additional workloads and hosts to measure the error beyond that example. | [Estimate coverage](TRAINING-ETA-RESULTS.json) · [#96](https://github.com/ZoriyAI/Robot-System/issues/96) |
| Why did the simulator reject my command? | Studio shows the reason and an isolated replay command. Three KVM guests agreed on the six refusal results. | [Replay receipts](SIMULATOR-REJECTIONS-RESULTS.json) · [#97](https://github.com/ZoriyAI/Robot-System/issues/97) |
| Why can't my MCP client discover the simulator tools? | MCP doctor discovered tools over stdio and read the Ubuntu simulator devices. The queue and device list stayed the same. Separate checks reproduced setup errors. | [Diagnosis](ROBOT-AGENTS.en.md#diagnose-a-connection-that-cannot-list-tools) · [#98](https://github.com/ZoriyAI/Robot-System/issues/98) |
| How do I repeat a public benchmark? | Link comparisons to their settings and commands. Repeat inference and training measurements from a downloaded release. | [#100](https://github.com/ZoriyAI/Robot-System/issues/100) |
| How do I use the adapter I just trained? | Use a verified adapter with the pinned base in Model Server. Detect an incompatible base before activation. | [#101](https://github.com/ZoriyAI/Robot-System/issues/101) |
| How can I service a Node while people are using it? | Pause new Main requests, let existing work finish, and resume the Node. Verified with a live cloud stream and a separate home model. | [#126](https://github.com/ZoriyAI/Robot-System/issues/126) · [Results](CLUSTER-NODE-MAINTENANCE-RESULTS.json) |
| Can I close the browser while a model is working? | Open the saved receipt after closing the client. Main retains a waiting job across restart and shows an unknown outcome when delivery and recovery are uncertain. | [#129](https://github.com/ZoriyAI/Robot-System/issues/129) · [Results](CLUSTER-BACKGROUND-JOBS-RESULTS.json) |

[Compare cluster Node workflows and acceptance checks](CLUSTER-NODE-MODES.en.md).

Host report export and shared skill recovery are already available. Independent platforms remain in [#33](https://github.com/ZoriyAI/Robot-System/issues/33). New device profiles, model families and additional clients need a named user scenario and their own tests.

An external report with the release, system, steps, and observed outcome helps close one of these items. [Report an issue](https://github.com/ZoriyAI/Robot-System/issues/new?template=user-problem.yml) · [Discuss your first run](https://github.com/ZoriyAI/Robot-System/discussions)
