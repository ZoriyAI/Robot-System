# What you can run with Robot-System today

[Русский](CLUSTER-READINESS.md) · [Showcase](https://zoriyai.github.io/Robot-System/#cluster-readiness)

## Choose by the problem

| I want to | Verified way to start | What to check |
| --- | --- | --- |
| Use a model from another computer | Start Model Server, register it in Main and connect a client. Home QEMU transferred a verified GGUF to a 32 GiB node. The project also installed a node on the provider's Ubuntu image on Vultr. | Select an active model and compare your prompts with the measured context and memory budget. [Setup](MODEL-SERVER.md) · [Home test](CLUSTER-NODE32-RESULTS.json) · [Vultr test](MAIN-PANEL-BOT-NODE-RESULTS.json) |
| Coordinate a team of agents | Use Service Node for tasks and approved notes. Add named workers and connect their Agent Nodes through Team MCP. | Confirm each role can read the task and the approved skill, then check a result by its exact task ID and SHA-256. [Team connection](TEAM-CONNECTION.en.md) · [Live proof](TEAM-WORKERS-RESULTS.json) |
| Stop two OpenCode workers competing for a single slot | Use current Main. The waiting worker keeps its task in the native queue until it can obtain a permit. | The single-slot test left the task available with zero attempts and later completed the same ID. Add a separate model or a matching ready replica for more inference capacity. [Operator guide](AGENT-WORKER.en.md#share-a-model-between-opencode-workers) · [Two-worker proof](OPENCODE-SHARED-MODEL-RESULTS.json) |
| Receive a review from one invited agent | Share the selected task, bind its report ID to the signed invitation and let the agent submit a bounded note. | Check the receipt in Studio and withdraw access when finished. A ZeroClaw and Qwen3-4B trial on Vultr returned the exact saved report. [Setup](CLOUD-REVIEW.en.md) · [Model result](OUTSIDE-REVIEW-BOT-RESULTS.json) |
| Start a Service Node after Docker runs out of default subnets | Choose an unused private /26 in a separate state directory. Studio checks overlaps against Docker and Ubuntu routes. | Read the queue and Basic Memory. In the QEMU trial an overlap was refused and the existing task stayed readable. [Setup](SERVICE-NODE.en.md#choose-a-private-range-for-a-new-service-node) · [Native test](SERVICE-NODE-NETWORK-RESULTS.json) |
| Teach a small model or test robot commands | Use Training VM for CPU LoRA and its held-out tests. Use simulator tools for available virtual devices or Robot X for the startup checklist and cold disk recovery. | Match the benchmark to its model, task and configuration. Real hardware requires its own adapter and acceptance. [Training](CPU-TRAINING.en.md) · [Simulator](ROBOT-SIMULATION.en.md) |

## How the research affected the releases

Grok Deep, Gemini and Kimi reviewed the cluster and its MCP architecture. Their reports helped prioritize individual worker identities, actual connection checks, a separate outside-review profile, short-lived permissions, returning evidence to the source task and an outward path from home. The native task queue preserves claims and results. The gateway checks a signed task and report ID. Studio shows what the operator can verify and withdraw. [Team MCP](TEAM-MCP.en.md) · [Outside-review connection](CLOUD-REVIEW.en.md)

Published timings have different scopes. Check a model’s generation rate in tokens per second, a worker’s end-to-end duration in seconds and a task’s quality against its expected outcome. The shared-model trial shows the time cost of admitting one worker at a time. Compare separately measured replicas, tasks and configuration before making a speed claim. [Measured runs](RELEASE-PERFORMANCE.json) · [Shared model trial](OPENCODE-SHARED-MODEL-RESULTS.json)

## What still needs its own acceptance

- A phone connected Grok through a temporary HTTPS endpoint and Grok returned the correct signed review to the native queue. A Grok routine also read the same ID and SHA-256. Kimi and Gemini enrollment and a persistent bridge for team tasks have separate acceptance. [Discovery verification](GROK-MCP-DISCOVERY-RESULTS.json) [Mobile Grok result](GROK-MCP-PHONE-RESULTS.json) [Hosted integration](https://github.com/ZoriyAI/Robot-System/issues/164) · [Grok Bot MCP](https://docs.grok.com/grok-bot/mcp) · [Kimi Hosted Agents](https://platform.kimi.ai/docs/hosted-agents/mcp) · [Gemini Managed Agents](https://blog.google/innovation-and-ai/technology/developers-tools/expanding-managed-agents-gemini-api/)
- Independent installation, verification on VMware Workstation and physical hardware, and the upgrade and rollback checks remain tracked for the regular release. [Release acceptance](https://github.com/ZoriyAI/Robot-System/issues/136) · [Public roadmap](PUBLIC-ROADMAP.en.md)
