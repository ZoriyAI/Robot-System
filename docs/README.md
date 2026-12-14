# Robot-System documentation

[Документация на русском](README.ru.md) · [Project overview](../README.md) · [Showcase](https://zoriyai.github.io/Robot-System/) · [Workflow video](https://zoriyai.github.io/Robot-System/#workflow) · [Discussions](https://github.com/ZoriyAI/Robot-System/discussions)

Start with the [user guide](USER-GUIDE.en.md). It takes you from checking the download to launching a workflow, inspecting its first result, and diagnosing common problems. The [four walkthroughs on the showcase](https://zoriyai.github.io/Robot-System/#use-cases) add an illustrated overview you can read on a phone.

| Task | Guide |
| --- | --- |
| Compare the four workflows at a glance | [Bilingual start page](WIKI-HOME.md) |
| Choose a workflow, get Studio running, and check the result | [User guide](USER-GUIDE.en.md) |
| Boot Robot X or create a training VM | [Quick start](QUICKSTART.en.md) |
| Show unfinished Robot X tasks after reopening a disk | [Checklist filter](STUDIO.en.md#filter-unfinished-tasks) |
| Build, diagnose, and use a guest from the browser | [Viewfinder Studio](STUDIO.en.md) |
| Build or install the UEFI ISO | [ISO installation](ISO.en.md) |
| Replay the demo and reproduce its commands | [Commands and results](DEMONSTRATIONS.en.md) |
| Understand the kernel, journal, and execution environments | [Architecture](ARCHITECTURE.en.md) |
| Call an action on a virtual device | [Simulator and HTTP API](ROBOT-SIMULATION.en.md) |
| Submit a task or call a skill over MCP | [Tasks, Skills, and MCP](ROBOT-AGENTS.en.md) |
| Fine-tune a model on a CPU | [CPU training guide](CPU-TRAINING.en.md) |
| Export a trained adapter and run it in Model Server | [Verified LoRA workflow](ADAPTER-EXPORT.en.md) |
| Continue an interrupted CPU training run | [Studio and CLI recovery](CPU-TRAINING.en.md#resume-interrupted-cpu-lora-training) · [Verification](LORA-RECOVERY-RESULTS.json) |
| Run a CPU model for OpenCode on a separate VM | [Model Server guide](MODEL-SERVER.md) · [Measurements](MODEL-SERVER-DESIGN.md) |
| See what needs internet access when running a model | [Model Server connections by step](MODEL-SERVER.md#when-the-vm-needs-internet) |
| Share a task queue and keep project notes after a restart | [Service Node](SERVICE-NODE.en.md) |
| Publish approved project notes and give agents read access | [Team Memory](TEAM-MEMORY.en.md) · [Native and Vultr verification](TEAM-MEMORY-RESULTS.json) |
| Queue independent work and review changes before agents edit shared files | [Team Plan and Git verification](TEAM-PLAN.en.md) · [Test record](TEAM-PLAN-RESULTS.json) |
| Start, pause, or resume a worker schedule in Studio | [Schedule guide](AGENT-WORKER.en.md#set-the-schedule-in-studio) · [Schedule verification](AGENT-SCHEDULE-RESULTS.json) |
| Review the result and reproduce the OpenCode run | [Agent worker setup](AGENT-WORKER.en.md) · [OpenCode record](AGENT-WORKER-RESULTS.json) |
| Plan nodes and move model files | [Cluster and datastore](MODEL-CLUSTER.en.md) |
| Connect several agents to the same instructions and skills | [MCP Node](CLUSTER-MCP.en.md#mcp-node) · [Team workflow](TEAM-WORKFLOW.en.md) |
| Send an agent a private letter and get a threaded reply | [Team Mail](TEAM-MAIL.en.md) · [Live results](TEAM-MAIL-RESULTS.json) |
| Give a remote agent a role address for the team queue and skills | [Team MCP](TEAM-MCP.en.md) · [Live connections and claims](TEAM-MCP-RESULTS.json) |
| Add a separate identity for the third and later workers | [Named workers](TEAM-WORKERS.en.md) · [Live claims and receipts](TEAM-WORKERS-RESULTS.json) |
| Verify that the selected roles actually read the queue and profile | [Team MCP connection test](TEAM-CONNECTION.en.md) · [Live results](TEAM-CONNECTION-RESULTS.json) |
| Share and withdraw one approved task for outside review | [Outside role](CLOUD-REVIEW.en.md) · [QEMU and Vultr test](CLOUD-REVIEW-RESULTS.json) |
| See what the cluster has verified by workflow | [Readiness guide](CLUSTER-READINESS.en.md) |
| Share one Main model between OpenCode workers | [Capacity and task admission](AGENT-WORKER.en.md#share-a-model-between-opencode-workers) · [Two-worker proof](OPENCODE-SHARED-MODEL-RESULTS.json) |
| Start a separate Service Node with a checked private IPv4 range | [Configure or diagnose the network](SERVICE-NODE.en.md#choose-a-private-range-for-a-new-service-node) · [Native evidence](SERVICE-NODE-NETWORK-RESULTS.json) |
| Let a Bot Node act on its invitation | [ZeroClaw setup](CLOUD-REVIEW.en.md#use-an-invitation-with-a-bot-node) · [Model review and receipt](OUTSIDE-REVIEW-BOT-RESULTS.json) |
| Issue a token with one signed report ID | [Invitation in Studio](CLOUD-REVIEW.en.md#issue-a-token-for-one-report-id) · [Vultr verification](CLOUD-SIGNED-INVITATION-RESULTS.json) |
| Read an outside report on the original task | [Studio and the bounded report tool](CLOUD-REVIEW.en.md#receive-a-report-on-the-same-task) · [Native receipt](CLOUD-PROPOSALS-RESULTS.json) |
| Bind the reviewer’s signed token to one approved task | [Task-scoped token](CLOUD-REVIEW.en.md#limit-the-token-to-one-task) · [Observed checks](CLOUD-TASK-TOKENS-RESULTS.json) |
| Configure a scheduled OpenCode worker with a Main model | [Agent Node](AGENT-NODE.en.md) · [Live setup and task results](AGENT-NODE-RESULTS.json) |
| Compare sequential and parallel team task completion | [Team scheduling measurements](TEAM-PRODUCTIVITY.en.md) · [Raw observations](TEAM-PRODUCTIVITY-RESULTS.json) |
| Inspect who owns a task and why it is waiting | [Team status](TEAM-STATUS.en.md) · [Native status and recovery evidence](TEAM-STATUS-RESULTS.json) |
| Verify GitHub Actions for an assigned commit | [GitHub checks in Studio](GITHUB-EVIDENCE.en.md) · [Live Studio and bot results](GITHUB-EVIDENCE-RESULTS.json) |
| Compare large GGUFs in a 64 GiB VM | [Tasks, charts, and reproduction](CPU-LARGE-MODELS.en.md) |
| Understand waiting and retries with multiple clients | [Model Server request queue](MODEL-SERVER.md#when-a-client-waits-for-its-turn) |
| Add models by catalog, Hugging Face link, or GGUF file | [Import and capacity checks](MODEL-SERVER.md#store-and-activate-a-gguf) · [Real import GIF](assets/model-server-import-preview.gif) |
| Inspect and reproduce measurements | [Tables](BENCHMARKS.en.md) · [CSV](CPU-LORA.csv) · [JSON](CPU-TRAINING-RESULTS.json) |
| Check priorities and find work to contribute | [Roadmap](ROADMAP.en.md) · [Public audit](PUBLIC-ROADMAP.en.md) |
| Verify artifacts and reproduce a release | [Release process](RELEASING.en.md) · [Software inventory](RELEASING.en.md#review-the-software-inventory) |

[How we choose improvements](PROBLEM-DRIVEN.md) · [Verification status](../monitoring/status.md) · [Review the showcase](SHOWCASE-REVIEW.md)
