# Connect team agents through one MCP address per role

[Русский](TEAM-MCP.md) · [Service Node](SERVICE-NODE.en.md) · [Shared skills](CLUSTER-MCP.en.md#mcp-node) · [Team workflow](TEAM-WORKFLOW.en.md)

Use Team MCP when a client on another machine needs the same instructions, skills and task queue as your local team. Give the client its role address and an expiring token. The gateway forwards task calls with that role's queue credential. The client only receives its own gateway token.

| Address | Who uses it | Available operations |
| --- | --- | --- |
| `/mcp/viewer` | A reviewer or an assistant that needs to see the work | Read task items and their notes. Read the shared instructions and skills. |
| `/mcp/worker-one` | The first worker | Read the same project, claim a task, renew its claim, move that task through the queue and release the claim. |
| `/mcp/worker-two` | The second worker | The same tool set, with a separate queue identity. |

An operator creates tasks in Studio. Team MCP exposes task notes from Task Orchestrator. Add the optional read-only [Team Memory library](TEAM-MEMORY.en.md) to share approved project decisions with those roles. The private Service Node vault has its own volume and stays on its local profile.

Add more roles in [named worker setup](TEAM-WORKERS.en.md). Omit `roles` to serve the viewer and all registered workers, or list the exact roles for this gateway. Each added role needs its own project token and gateway key.

## Start the gateway

1. Start Service Node and obtain an approved instructions and skills profile from MCP Node. Use the profile directory that contains `manifest.json`.
2. Use Python with the project's MCP dependency and the verified agentgateway 1.8.1 Linux x86‑64 binary. Use a private local folder for the gateway settings. [MCP Node prerequisites](CLUSTER-MCP.en.md#mcp-node)
3. Save these settings in that folder. Paths can be absolute or relative to the settings file. `service_state` is the private Service Node state directory. For a separate machine, provide the same project's `service.json` in a private directory. Set `task_port` to the loopback end of an approved connection to the queue, such as an SSH forward. List only the roles you intend to serve. Include a copy of the current `api-tokens.json` when serving named roles or shared receipts. Copy the selected native role keys, using `gateway-worker-qa.key` for a worker route with receipt sharing and `viewer.key` for the viewer. Keep the operator key on Service Node.
4. Point `issuer` and `jwks` at the identity you trust to sign the client tokens. The JWKS file holds public verification keys. Tokens must carry that exact issuer and audience, the Service Node project ID in `project`, and the role name in both `role` and `sub`. Give each role to one worker. Issue short-lived tokens.

```json
{
  "gateway_binary": "/absolute/path/to/agentgateway-linux-amd64",
  "service_state": "/absolute/path/to/private-service-state",
  "profile": "/absolute/path/to/approved-profile",
  "issuer": "https://identity.example.org",
  "audience": "robot-system-team",
  "jwks": "public-verification-keys.json",
  "listen_port": 39365,
  "roles": ["viewer", "worker-one", "worker-two"]
}
```

```sh
python3 -B -m model_server.team_mcp_node /absolute/path/to/team.json --check
python3 -B -m model_server.team_mcp_node /absolute/path/to/team.json
```

`--check` validates the pinned gateway configuration and prints the project and role addresses without printing credential values. Check the live queue from your MCP client after starting. For another machine, use a protected SSH connection between its local client port and the gateway's loopback listener. An address beginning with `127.0.0.1` means the machine where that client runs.

Use `team_status_read` to see ready and blocked tasks, inspect a worker lease by ID, or explain an item waiting on a dependency. The same state is available in Studio. [Team status and local metrics](TEAM-STATUS.en.md)

Use the [Team MCP connection check](TEAM-CONNECTION.en.md) to verify actual role access and the approved profile before starting a worker.

Give a reviewer one approved assignment with the [outside review route](CLOUD-REVIEW.en.md). It has its own profile and a narrow task lookup.

The managed GitHub review skill uses `github_checks_read` for one operator-selected public repository and an exact pull request head. [GitHub setup and read-only tool](GITHUB-EVIDENCE.en.md)

Use `team_attempt_read` for [results from a scheduled Agent Node](TEAM-ATTEMPTS.en.md) when sharing is enabled. Viewer tokens can look up the exact receipt. The scheduled worker records it with its own role.

Use `team_attempt_metrics_read` to [read measured adapter times and token coverage](TEAM-METRICS.en.md). You can query an exact receipt with the same viewer token.

Use [Team Mail](TEAM-MAIL.en.md) for private handoffs and replies with a delivery receipt. Open the mailbox in the same client alongside its queue and skills connections.

## Tools on the Service Node

| Tools | What they do for the team |
| --- | --- |
| `items_read`, `notes_read`, `advance` | Task Orchestrator reads assignments and dependencies. The worker route claims, renews, releases and advances work with its scoped credential. |
| `bm_list`, `bm_search`, `bm_read` | The Team Memory vault lets agents retrieve approved decisions and verify the exact note when joining an assignment. |
| `cluster_instructions`, `skills_list`, `skills_read` | The project profile provides role instructions and the exact version of a shared skill. Agents can follow the same procedure from different machines. |
| `team_status_read` | Shows the owner of a current lease and why an item is waiting. The operator sees the same queue in Studio. |
| `github_checks_read` | Returns a compact view of checks from one selected public repository and its exact review commit. |
| `team_attempt_read`, `team_attempt_submit` | A scheduled worker saves bounded result metadata while it holds the task. Another agent opens the same receipt and digest by ID. |
| `team_attempt_metrics_read` | Reports elapsed adapter work time, outcomes and the coverage of OpenCode token counts for a task or exact receipt. |

## Add the connection in OpenCode 2

To create a scheduled OpenCode worker and pick a model from Main, follow the [Agent Node guide](AGENT-NODE.en.md). The steps below connect an interactive OpenCode project to a role.

Use the role address from the previous step. The example assumes the remote viewer can reach the local forwarded port. Store the viewer token in the client's environment.

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "robot-system-team": {
        "type": "remote",
        "url": "http://127.0.0.1:39365/mcp/viewer",
        "oauth": false,
        "headers": { "Authorization": "Bearer {env:ROBOT_TEAM_MCP_TOKEN}" }
      }
    }
  }
}
```

1. List tools. Confirm `cluster_instructions`, `skills_list`, `skills_read` and `items_read` appear.
2. Read `robot-system-agent` with its listed revision. Compare the SHA‑256 with the shared registry.
3. Read a task by its Studio ID. A worker may claim a task it has been assigned. Handle a `claim_held` response by leaving the other worker's claim alone.
4. Keep the agent's changes in an assigned worktree and pass the exact commit to the reviewer. [Git and review workflow](TEAM-WORKFLOW.en.md)

## Give ZeroClaw a read-only task

The packaged stdio adapter works with the ZeroClaw 0.9.0 used by Bot Node. Put the viewer token in an owner-only file and choose the exact task to review. In a dedicated bot profile, register the server and add the `team` bundle to the agent's `mcp_bundles`. Allow `team__read_shared_receipt` in that profile's tool policy.

```toml
[[mcp.servers]]
name = "team"
command = "/usr/bin/env"
args = ["PYTHONPATH=/absolute/path/to/Robot-System", "/absolute/path/to/mcp-python", "-B", "-m", "model_server.team_mcp_bot", "--endpoint", "http://127.0.0.1:39365/mcp/viewer", "--token-file", "/private/team-viewer.jwt", "--task-id", "00000000-0000-4000-8000-000000000000"]

[mcp_bundles.team]
servers = ["team"]
```

Replace the sample UUID with the Studio task ID. Ask the bot to call `team__read_shared_receipt` and return its task ID and skill SHA‑256. The adapter checks the ID against the queue and hashes the skill bytes. Use `--revision` when your approved `robot-system-agent` skill uses a later revision.

## Verified environment

Pinned agentgateway 1.8.1 used the queue from a separate Ubuntu QEMU guest through SSH. Three clients read the same skill and task. Two workers competed for one task. One received the claim and the other received `not_claim_holder` when it tried to release that claim. A viewer on the existing Vultr CPU Node independently read the exact skill and task ID through SSH in 6.257 seconds. Its tool list provided reading access. [Test record](TEAM-MCP-RESULTS.json)

In a separate run, the installed ZeroClaw 0.9.0 and its existing Qwen3‑4B model used the packaged stdio adapter from that Vultr Node. The final reply matched the exact task ID and skill hash in 35.009 seconds. [Bot record and adapter source hash](TEAM-MCP-RESULTS.json)

These runs use loopback endpoints and SSH forwarding. Direct hosted-client OAuth enrollment remains a separate deployment test. [Agentgateway target credentials](https://agentgateway.dev/docs/standalone/latest/documentation/mcp/configuration-modes/#authentication-with-multiplexing)
