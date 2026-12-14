# Run a scheduled agent with Service Node

[Русский](AGENT-WORKER.md) · [Service Node setup](SERVICE-NODE.en.md) · [MCP Node and shared skills](CLUSTER-MCP.en.md#mcp-node)

Use this when you want an agent to pick up work while you are away and leave the result for you to review. The Service Node maintains the queue. A small worker checks it on schedule and starts the adapter you selected only after receiving a task claim.

For a worker that runs OpenCode on a model from Main, use the guided [Agent Node setup](AGENT-NODE.en.md). This guide also covers attaching your own adapter.

## Try one task

1. In Viewfinder Studio, select **Setup → Service Node for team tasks and memory**. Start the service and create a small test task. Give it a concrete result, such as a summary of the test case the agent will inspect.
2. Locate the Service Node's private workspace. In a Studio release ZIP it defaults to `.runs/studio-service-node`. If you used the CLI, use the same path you passed as `--state`. Run the worker as the workspace owner.
3. Save the example below as a local executable named `review-adapter.py`. Give it execute permission with `chmod u+x review-adapter.py`. It provides a first round trip with a short deterministic response.
4. In the unpacked Robot-System directory, run one queue check. It claims at most one task. Run it again with an empty queue and look for `"status": "idle"` and `"runner_started": false`.

```sh
python3 -B -m service_node.worker \
  --state "$PWD/.runs/studio-service-node" \
  --role worker-one --runner "$PWD/review-adapter.py" --timeout 600
```

```python
#!/usr/bin/env python3
import json
import sys

task = json.load(sys.stdin)
json.dump({
    "task_id": task["task_id"],
    "summary": "The local adapter read the assigned task.",
    "evidence": ["Read the exact task ID from the Service Node worker."],
}, sys.stdout)
```

## Connect your agent

An adapter is a trusted local program you select. It receives one JSON object on standard input with `task_id`, `title`, `description`, `project` and `attempt_id`. It must print a single JSON object on standard output with the same task ID, a short `summary`, and a list of `evidence` strings. An adapter can call OpenCode 2 through Main, run a reviewed local test, or use an approved bot integration. Place progress messages on standard error. Use a dedicated adapter configuration for any model or skill credentials it needs. The worker passes neither its queue key nor the operator key to the process environment.

Configure OpenCode 2 with the Model Server address from Main. Give it the MCP Node connection with the shared `robot-system-agent` skill. The supervised worker already owns the task claim, so the adapter and agent only work on the task received on standard input. For repository work, assign a private worktree and ask a reviewer to check the exact commit. Grant tools and repository permissions through the adapter's own configuration. [Main and OpenCode](MODEL-CLUSTER.en.md) · [Review and Git worktrees](TEAM-WORKFLOW.en.md)

## Set the schedule in Studio

1. Sign in to Ubuntu as the account that runs Studio. Start Service Node and prepare the adapter as above.
2. Under **Setup → Service Node → Run agents on a schedule**, choose **Worker 1** or **Worker 2**. Enter the full adapter path, including any spaces, and choose how often to check the queue. Start with 300 seconds for ordinary work. **Save and start** runs the first check in a few seconds and saves the settings.
3. Submit a small test task. Under **Agent work receipts**, open **Task ID and evidence** to compare the full ID with the one you received when submitting the task.
4. Click **Pause checks** to stop future checks. Any adapter already running keeps its lease and can finish. **Resume checks** uses the saved adapter and interval. Use the role selector to configure each worker independently.

When two workers look for the same task, Task Orchestrator grants one claim. After a check or task finishes, the timer waits for the selected interval. The timer uses the current account's systemd user manager. The settings stay on disk when Studio closes. For unattended work after logout or reboot, an administrator can explicitly enable lingering for that account. [systemd timer behavior](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html) · [User manager after logout](https://www.freedesktop.org/software/systemd/man/latest/loginctl.html#enable-linger%20%5BUSER%E2%80%A6%5D)

Use the CLI from the installation directory when the guest has no browser.

```sh
python3 -B -m service_node.schedule --state "$PWD/.runs/studio-service-node" \
  --role worker-one configure --runner "$PWD/review-adapter.py" --interval 300
python3 -B -m service_node.schedule --state "$PWD/.runs/studio-service-node" \
  --role worker-one status
```

Replace `status` with `pause` or `resume` to manage the selected timer. Check the printed settings and active state. When a unit file has been edited by another tool, Studio shows a conflict and keeps the existing file. Review that file before retrying.

## Review the outcome in Studio

Open **Setup → Service Node → Agent work receipts**. Match the task ID from the form. A valid result appears as **Awaiting review**, with its elapsed time, summary and evidence. If you use a private state directory created in the CLI, open it with `python3 -B studio.py --open --service-state /absolute/path/to/service-workspace`.

The worker renews its claim while the adapter runs and checks ownership again before accepting a result. If the adapter fails, times out, returns another task's ID, or loses the claim, read the attempt status and decide whether to move the item back to the queue. A failed attempt leaves the task in its working state for review. After the adapter exits, the worker checks its process group for remaining children. If shutdown cannot be verified, the worker reports the error and retains the claim for operator review. Studio keeps the receipt after reloading. The adapter's raw logs are private files beneath `attempts/`. Task completion and Git publication require a separate decision.

## What the test verified

| Scenario | Observed result |
| --- | --- |
| Two timers in an Ubuntu QEMU guest | Four empty checks, zero adapter starts. One queued task started one adapter and produced one review receipt. |
| Scheduled OpenCode 2.5.1 on Qwen3.8‑27B Q4_K_M through Main | One native `skills_read` call returned the shared Main skill. The real model's final answer matched its SHA‑256. OpenCode took 204.357 seconds and the worker took 209.178 seconds. |
| Shared agent skill | Two independent native MCP readers returned identical bytes and the same SHA‑256. |
| Studio activity | Two real test receipts read back after reload. English and Russian at 390 and 1280 px. The activity endpoint returned 403 without Studio authorization. |

The first row uses the deterministic adapter. The second row uses the real CPU model in a separate run. The displayed times cover these specific workloads. [Full test record](AGENT-WORKER-RESULTS.json)

The Studio scheduling test used real systemd user units and the native queue in a separate Ubuntu guest run. Both timers checked an empty queue. A task submitted while the schedules were active started one adapter. Pausing the timer during the run kept the result, and Studio showed the active settings after reopening the page. [Scheduling test](AGENT-SCHEDULE-RESULTS.json)

## When the queue stops answering

The worker periodically renews the task claim during its attempt. A temporary transport failure allows one retry if the last confirmed lease still leaves time to stop the adapter. An explicit refusal ends the attempt immediately. The worker measures available time using its monotonic clock. After slow setup, it can confirm a shorter claim before starting the adapter. Once the adapter runs, the worker keeps time for both a heartbeat and shutdown. After shutdown, it confirms ownership within the remaining lease before saving a result.

In **Agent work receipts**, an unconfirmed renewal is visible as a separate result. Its private report stays on the worker for inspection. In **Team work now**, open the task to see its current claim and gate before deciding whether to reassign it.

The live Ubuntu trial sent one HTTP 503 at the heartbeat boundary. The previous worker stopped; the updated worker confirmed the renewal and produced a valid result. Two consecutive errors stopped the adapter without a shared result, and an explicit native refusal took one heartbeat call. A separate real Vultr model task also shared its exact receipt after one injected error. [All trials and timings](WORKER-LEASE-RESULTS.json)

~~~sh
python3 -B -m unittest discover -s tests -p 'test_service_node_worker.py'
~~~

## Share a model between OpenCode workers

Register a distinct Team MCP role for each Agent Node. In Studio give each role its own connection and choose the model from Main. Start with independent tasks, for example a code review and a documentation check. For work in one repository, use [separate file assignments and explicit dependencies](TEAM-PLAN.en.md).

With current Main, a worker obtains a model permit before it reserves any task. Main counts live permits independently by model and caps them by ready replicas. The permit is released when the attempt ends and expires if the worker disappears. Older gateways fall back to reading capacity, when available, and then to their established queue behavior. Interactive chat and background jobs use Main's normal inference routing.

With one model slot, the second OpenCode worker waits without starting an adapter. Give independent tasks different models on different inference resources, or add a matching ready replica under Main's same model ID and deployment revision. Two Agent Nodes alone share the model's capacity.

The private test used two Ubuntu QEMU guests and the same Vultr Qwen3-4B. With the earlier connection both task leases overlapped, and the pair took **83.995 s**. With the private gateway configured for one protected Agent Node slot, the second worker returned **waiting for model** in **1.465 s**. Its task remained queued with zero attempts and later completed under the same ID. Both decisions passed the expected outcome check in each run. The protected pair took **127.403 s**, including the controlled wait and retry. [Run IDs, digests and timings](OPENCODE-SHARED-MODEL-RESULTS.json)
