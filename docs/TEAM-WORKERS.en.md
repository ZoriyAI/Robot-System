# Add a named worker to your team

[Русский](TEAM-WORKERS.md) · [Team MCP](TEAM-MCP.en.md) · [Agent Node](AGENT-NODE.en.md)

Each worker has a stable ID, its own queue identity and a role address such as `/mcp/worker-qa`. Use it to tell who holds a task and which worker produced the report. The existing `worker-one` and `worker-two` roles keep their credentials and work history.

## Add a role in Viewfinder Studio

1. Pause worker schedules and wait for active work to finish. In **Service Node for team tasks and memory**, select **Stop services**. The queue and notes remain on their existing volumes.
2. Expand **Add a worker identity**. Enter an ID such as `worker-qa` and select **Add worker**. IDs start with `worker-` and use lowercase Latin letters, digits and single hyphens, with a maximum of 32 characters.
3. Start the Service Node again. In the Team MCP configuration, include the new role if you use an explicit `roles` list. With that field omitted the gateway loads all registered worker roles and the viewer. Restart Team MCP and use `--check` to confirm the new role address.
4. Issue a role token for the same project with the new ID in `sub` and `role`. Issue a separate viewer token for instructions and skills. A remote Agent Node uses these gateway tokens. Restricted native queue keys stay with the Service Node and the configured gateway.
5. Open **Agent Node with OpenCode** and select the worker. When Studio runs on another machine, use **Use a worker from another Service Node**, enter the ID and select **Select this worker**. Check the connection, choose the model from Main and save the schedule.
6. Create a small review task. Open its task ID in Studio and check the current worker and the shared report. An enabled [shared result](TEAM-ATTEMPTS.en.md) displays the worker ID next to the model.

Use the same stop and restart procedure from the terminal. Run the command from the unpacked Robot-System directory with your existing state path.

~~~sh
python3 -B -m service_node --state ./service-workspace register-worker --role worker-qa
~~~

## Verified on Ubuntu and Vultr

The Ubuntu QEMU queue kept the existing task and credentials when the third worker was added. Two existing roles raced for the same task and one received the claim. The new role could not release that claim while it was held. A viewer from another project was refused.

After the original worker released the task, the scheduled `worker-qa` used OpenCode and Qwen3‑4B through Main on Vultr. The adapter ran for **28.617 s**. From setup to the shared receipt took **42.237 s**. The original worker then read the report by the original task ID, and the hash matched the private receipt. These timings describe one review on this configuration.

A separate gateway read the same result using the two scoped queue keys for the viewer and worker route. A legacy viewer-only gateway still read the exact task using a single viewer key.

[English Studio capture](assets/studio-named-worker.en.png) · [Verification record](TEAM-WORKERS-RESULTS.json)
