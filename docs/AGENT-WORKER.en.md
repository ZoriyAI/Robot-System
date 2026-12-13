# Run a scheduled agent with Service Node

[Русский](AGENT-WORKER.md) · [Service Node setup](SERVICE-NODE.en.md) · [MCP Node and shared skills](CLUSTER-MCP.en.md#mcp-node)

Use this when you want an agent to pick up work while you are away and leave the result for you to review. The Service Node maintains the queue. A small worker checks it on schedule and starts the adapter you selected only after receiving a task claim.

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

To repeat the check on Linux, schedule the same command with systemd as the workspace owner. Use the installation directory as the timer service's working directory and absolute paths for the private state and adapter. Five minutes is a reasonable starting interval. Assign a different role to each worker. If two workers ask for one queued task, Task Orchestrator grants one claim. The periodic job exits after one poll or one adapter run. The schedule itself is configured outside Studio in this release.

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
