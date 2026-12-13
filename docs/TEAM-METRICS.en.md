# Measure Agent Node work

[Русский](TEAM-METRICS.md) · [Shared results](TEAM-ATTEMPTS.en.md) · [Team scheduling timings](TEAM-PRODUCTIVITY.en.md)

Use one task ID to see its shared results, elapsed adapter time and any recorded OpenCode token counts. This helps compare work done under the same conditions. The queue keeps operator approval separate from an agent result ready for review.

## Open measurements in Studio

1. In **Setup → Team work now**, open a task.
2. Select **Read shared results**, then **Show time and tokens**.
3. Check how many attempts have complete input and output counts. For a single attempt, use **Find by receipt ID** before opening the measurements.

Upgrade Team MCP and check and save the worker connections again to enable usage reporting. Existing receipts stay accessible. When their runtime had no usage data or the adapter could not finish a measured step, Studio shows **Unavailable** for the missing total.

## Read measurements through MCP

Call `team_attempt_metrics_read` with a full `task_id`. Pass a `receipt_id` to measure one exact result. The response covers the returned receipts and reports truncation. Each included attempt counts once. A recorded zero is a measurement.

### What the numbers cover

- **Adapter time** starts before the approved adapter launches and includes the model request and receipt validation. Sums of adapter times count work across workers, including overlapping work.
- **Input and output tokens** come from distinct finished OpenCode steps. Input and output must both be present for a step to count. The summary reports how many attempts are fully covered. Cache and reasoning counters remain available in JSON when the runtime supplied them.
- **Results ready for review** count validated agent receipts. Queue approval still follows the task's workflow.
- A limited receipt list or missing counters reduces coverage. Totals only cover measured steps. They are not estimates of model throughput, GPU utilization or project-wide token consumption.

[Repeated workload and raw counter verification](TEAM-METRICS-RESULTS.json) · [OpenCode JSON output](https://opencode.ai/docs/cli/)
