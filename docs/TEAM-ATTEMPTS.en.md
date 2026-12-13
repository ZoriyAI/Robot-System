# Share Agent Node results

[Русский](TEAM-ATTEMPTS.md) · [Agent Node](AGENT-NODE.en.md) · [Team MCP](TEAM-MCP.en.md)

A shared receipt tells an operator or another agent which worker ran the task, which model it used, when it saved the result and how long the adapter ran. It links the queue item to the original report through a receipt ID and SHA‑256. A result submitted for review still needs an operator's decision.

## Read a result from Studio

1. Open **Setup → Team work now** on the Service Node.
2. Select the task, or enter its full ID in the search field.
3. Select **Read shared results**. Expand **Receipt reference and hash** to see the exact ID and digest. Copy the task and receipt IDs to give another team member the same reference.

If a list is marked as limited, open **Find by receipt ID** and enter that exact ID. The output is a receipt summary. The original report and logs remain on the worker, with the same access as before.

## Turn sharing on

A new Service Node started in Studio has sharing prepared. Start the [Team MCP gateway](TEAM-MCP.en.md#start-the-gateway). In each Agent Node, check the connections and save the worker again so the tool list can be confirmed. Give each scheduled worker a distinct role.

For a previous queue, pause its workers and allow their current tasks to finish. Stop the Service Node. Open **Share agent results with the team** and select **Enable sharing**. Start the Service Node, then restart its Team MCP gateway and check and save the Agent Node connections again. The same queue and original access keys are retained.

~~~sh
python3 -B -m service_node --state ./my-service-state init --share-attempts
~~~

For an existing stopped queue, use `enable-attempt-sharing` with the same state directory instead of `init --share-attempts`.

In Studio, [measure time and token usage](TEAM-METRICS.en.md) from the same task and receipt. The receipt remains available when the runtime could not report token counts.

## Retrieve the exact receipt through MCP

Call `team_attempt_read` with a full `task_id`. Supply `receipt_id` to read one exact result. The viewer and worker routes can read results for the assigned project. The worker route submits a bounded receipt while it holds the matching lease. The model still has only the viewer connection. Receipt summaries carry status and timing fields. Source text, commands, paths, prompts and logs remain on the Agent Node.

An identical retry during the lease resolves to the same native note. A different payload for the same lease is rejected. A private receipt with an unconfirmed publication remains on the worker. The worker times are elapsed adapter time, including startup. They can help find slow steps without treating them as model token rates.

[Live test and timing definitions](TEAM-ATTEMPTS-RESULTS.json)
