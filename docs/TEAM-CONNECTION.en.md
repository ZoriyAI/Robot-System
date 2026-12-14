# Verify Team MCP before starting an Agent Node

[Русский](TEAM-CONNECTION.md) · [Team MCP](TEAM-MCP.en.md) · [Agent Node](AGENT-NODE.en.md)

Use this check when a worker is new, a role token has changed, or an agent on another machine can reach the gateway but cannot read its task. Studio checks the actual queue and an approved skill from the profile. You can run the check before setting up Main, OpenCode or a worker schedule.

## In Viewfinder Studio

1. Open **Setup → Agent Node with OpenCode**. Select the worker and fill in the **Team MCP gateway address** and both role tokens. If you configured the worker before, empty token fields use its saved tokens. The gateway address is local to the machine running Studio. Use the local endpoint of your protected SSH connection if the gateway is on another machine.
2. Expand **Test Team MCP separately**. Enter the full ID of a task the worker should be able to read, or leave the field empty for a bounded queue read. Select **Verify Team MCP**.
3. Read the two role results. A verified catalog means the gateway returned the required tools and the expected access. A verified queue read means the native queue answered. With a task ID, Studio checks that each role returned that same ID.
4. Check **Approved instructions** and **Approved skill**. The check reads the files and recomputes their SHA‑256. It uses the listed revision of `robot-system-agent` if available, or the first available published skill. A profile without approved skills still reports the state of its instructions and queue.

Studio lists additional viewer tools when the gateway advertises them. This screen verifies its own queue and profile calls. Use the individual guides to verify [Team Memory](TEAM-MEMORY.en.md), [GitHub checks](GITHUB-EVIDENCE.en.md) and [shared receipts](TEAM-ATTEMPTS.en.md). The connection result contains role names, diagnostic states and verified hashes. It excludes the returned task and profile text.

## Use the result

| Result | What to check |
| --- | --- |
| Token was refused | Check that the token is current and issued for the exact project and role. |
| Unexpected tool access | Check the selected route in the Team MCP configuration and its allowed tools. |
| Could not read the requested task ID | Reopen the task in Studio and use its full ID. Check that the role can read the task. |
| Service did not respond | Check that the gateway, queue and SSH connection are running, then verify again. |
| Could not verify the response | Check the configured route and the approved profile manifest and hashes. |

For a saved worker, the same check is available in the terminal. This example sends only a task ID and uses the saved Team MCP connection.

~~~sh
printf '%s\n' '{"task_id":"00000000-0000-4000-8000-000000000000"}' |
  python3 -B -m service_node.agent_node --state ./my-agent-state --role worker-qa team-check
~~~

## Verified result

In Ubuntu QEMU, both roles read the same task and verified the profile in **6.414 s** on the private test connection. Separate runs confirmed a bounded queue read, rejected an expired worker token and reported an unavailable task ID. The original queue state and shared report remained readable with the same values. English desktop and Russian 390 px Studio checks verified the live result and keyboard focus.

[Studio capture](assets/studio-team-connection.en.png) · [Validation record](TEAM-CONNECTION-RESULTS.json) · [Hosted client work](https://github.com/ZoriyAI/Robot-System/issues/164)
