# See what the team is working on

[Русский](TEAM-STATUS.md) · [Service Node](SERVICE-NODE.en.md) · [Team MCP](TEAM-MCP.en.md)

Use **Team work now** in Viewfinder Studio when several agents share a queue. The panel shows what can start, what is in progress or review, and what is blocked. It reads the existing scoped queue, including active and expired worker leases.

## Find why a task is waiting

1. In **Setup → Service Node**, open **Team work now** and click **Refresh queue state**. The panel shows totals and up to eight entries in each group.
2. Select a listed task, or paste the ID from a work receipt. Studio resolves the short queue ID and shows the full ID, current role, worker lease and any reported reason the task cannot advance.
3. For a dependency, open its task from the same panel. For a required note or a resource lease, check the indicated condition before handing work to another agent.

The queue overview and selected task show their own last confirmed read times. If the service cannot answer, Studio reports that state as unavailable and leaves the affected view empty until a refreshed read succeeds.

In the Ubuntu guest test, one worker held the lease and the other received a refusal. The status tool reported expiry and the dependency on an operator's review. After stopping and restarting the test queue, the same task ID and dependency returned. The stop, outage check and restart took 19.476 seconds. [Live screen](assets/studio-team-status.en.png) · [Test results](TEAM-STATUS-RESULTS.json)

Open **Read shared results** on a selected task to see [the worker and its receipt](TEAM-ATTEMPTS.en.md). The task status above shows the current queue phase.

## Read the same state through MCP

The existing [Team MCP gateway](TEAM-MCP.en.md#start-the-gateway) gives each enabled role the read tool `team_status_read`. Call it with `{}` for a queue snapshot. Use `{"task_id":"<full or short task ID>"}` for the selected task. Compare its `project`, `observed_at`, and full returned ID before using the result. The tool uses the native queue's permissions and gate evaluation.

## Observe MCP call outcomes

To scrape the existing gateway, add `"metrics_port": 39495` to your private Team MCP settings. Choose an unused port. Run the gateway's `--check` command first. It prints the local metrics address. After restarting your Team MCP process, request the metrics from that machine.

~~~sh
curl -fsS http://127.0.0.1:39495/metrics
~~~

Look at `agentgateway_mcp_requests_total` for `method="tools/call"`. A result with `outcome="tool_error"` records a failed tool even if the HTTP request succeeded. Keep the endpoint on loopback. Forward it only through your approved private connection if your collector runs elsewhere. [Agentgateway MCP metrics](https://agentgateway.dev/docs/standalone/latest/documentation/mcp/mcp-observability/)
