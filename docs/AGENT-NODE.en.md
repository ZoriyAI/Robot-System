# Connect an OpenCode Agent Node

[Русский](AGENT-NODE.md) · [Team MCP](TEAM-MCP.en.md) · [Team scheduling measurements](TEAM-PRODUCTIVITY.en.md)

An Agent Node takes a task from your team's queue and uses a model served by Main. You can put the worker on a spare Linux machine while the model stays on the computer that has the memory for it. The supplied workflow handles read-only inspections and review tasks and leaves a receipt for an operator.

## Set up your first worker

1. On the Agent Node's Ubuntu machine, make the [OpenCode 2 Linux x86-64 executable](https://github.com/anomalyco/opencode/releases/tag/v2.5.1) available and note its path. The setup checks the installed version. Use a dedicated user account for an unattended worker.
2. Start Main with a tool-capable model. In the [Main panel](MODEL-CLUSTER.en.md), get the client API address and key. Use the local API address ending in `/v1`. For a separate computer, use the loopback endpoint of your approved SSH connection.
3. With your [Team MCP gateway](TEAM-MCP.en.md#start-the-gateway), get the gateway address, a token for **Worker 1** and a token for **Viewer** from the same project. Give a second worker its own **Worker 2** token. OpenCode gets the viewer connection for instructions, skills and approved notes. The scheduling worker uses its separate queue identity.
4. Open the application. In **Setup → Agent Node with OpenCode**, expand **Set up an OpenCode worker**. Enter the OpenCode path, Main API address and key, Team MCP address and both tokens. Select **Check connections and find models**. Choose a ready model and use **Save and start**.

~~~sh
python3 -B install.py agent-node --state ./my-agent-state --open
~~~

The timer runs under the same Linux account as Studio. Choose a longer interval for routine work. If each model check must continue after logout, use the [user service procedure](AGENT-WORKER.en.md#set-the-schedule-in-studio). The model can accept a task only while both Main and Team MCP are reachable.

[Verify Team MCP separately](TEAM-CONNECTION.en.md) to check the queue and approved skill before setting up the model or timer.

For a third and later worker, [register its ID on the Service Node](TEAM-WORKERS.en.md). On a separate Agent Node, choose **Use a worker from another Service Node** and enter the ID before checking the role token.

## Give it a task and review the receipt

Submit a small review in [Service Node](SERVICE-NODE.en.md). Define what to check and the evidence you expect. If the decision depends on a rule, add the exact `approved/…​.md` path from [Team Memory](TEAM-MEMORY.en.md). The runner verifies the stored bytes and the approved Markdown hash in the note's path before sending the task to OpenCode. It requires the returned note path, SHA‑256 and an explanation of how the rule affected the result. Review the explanation before approving the task.

For an approved skill, put its name and revision in the task as `skill:team-memory@1`. The worker reads that skill through Team MCP and checks the exact Markdown hash. In **Model limits**, the default mode gives OpenCode the verified context in one model turn. Choose **Let OpenCode use read-only MCP tools** when the model needs to find information during the task. This mode allows up to four model steps.

In the Agent Node's Studio panel, select the worker and click **Refresh activity**. Open **Task ID and evidence** to match the exact ID. **Pause checks** stops future queue checks. Work already accepted can finish and leave a receipt. Use **Resume checks** to restart the same schedule.

An empty queue can be checked without opening a model session. If the connection is down or a credential has expired, check the addresses and replace the affected key or token in the same form. If the OpenCode executable moved, enter the new path and run the same connection check. Saved credentials are reused when their fields are empty. Keep the private state folder to retain settings and receipts.

Use a dedicated Agent Node when the machine has a system-managed OpenCode policy under `/etc/opencode`. System policy takes precedence over the model tool permissions selected by Studio. [OpenCode configuration precedence](https://opencode.ai/docs/config/#locations)

## Let the queue wait for an available model

In **Setup → Agent Node with OpenCode**, select the worker and click **Refresh activity**. Below the connection status, Studio shows the last availability check and its time. If all slots are busy or Main cannot confirm availability, the worker leaves the task in the queue. A worker with another ready model can take it.

Other clients can ask the Main MCP tool `model_availability` for a model's status. An application that already uses the Main client API can read `GET /v1/model-capacity?model=MODEL_ID` with the same key. A ready observation describes the available slots at that time. The request to Main still admits work separately, so two workers can race for a slot. Older Main versions return HTTP 404 to this check and the worker uses the previous queue behavior.

In an Ubuntu guest test, a controlled busy home slot was reported after **9.473 s** and started **zero** model attempts. A second worker used Qwen3‑4B on Vultr and returned the same queued task for review in **105.706 s** of adapter time. [Capture](assets/studio-agent-capacity.en.png) · [Live test and timing definitions](MODEL-ADMISSION-RESULTS.json)

With [shared results enabled on the Service Node](TEAM-ATTEMPTS.en.md), Agent Node copies a receipt summary to the task. **Receipt shared with the team** identifies an acknowledged write. **The private receipt is saved** appears when the queue could not confirm publication.

## Run from a terminal

Use the same private state path as Studio. The one-time check picks at most one task.

~~~sh
python3 -B -m service_node.agent_node --state ./my-agent-state --role worker-one status
python3 -B -m service_node.agent_node --state ./my-agent-state --role worker-one run-once
~~~

In the verified Ubuntu guest, the English desktop and Russian mobile layouts each discovered two ready models from Main and configured an independent systemd worker. Two empty checks started zero adapters. A scheduled OpenCode task using the Vultr Qwen3‑4B through Main finished in **98.499 s**. It applied the saved rule and returned `HOLD` because the task had no owner. Studio recovered its receipt with the exact note and skill hashes. [Rendered receipt](assets/studio-agent-node-receipt.en.png) · [All attempts and timings](AGENT-NODE-RESULTS.json)

In the first cloud tool-mode attempt, the initial step received **3,559 input tokens** and the task reached its timer limit. In the successful prepared-context attempt on the same model, OpenCode received **1,121 input tokens** and returned 310 output tokens. The worker had already verified the note and skill through Team MCP. The two tasks tested the same rule with different tool settings and wording. [Result definitions](AGENT-NODE-RESULTS.json)

A separate reviewed-source trial on the home Qwen3.8‑27B took 386.025 s and returned prose with simulated tool-call markup. The runner kept it as a failed attempt. The model session recorded zero actual tool calls. [Attempt results](AGENT-NODE-RESULTS.json)
