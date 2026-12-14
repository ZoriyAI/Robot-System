# Give an outside reviewer access to one approved task

[Русский](CLOUD-REVIEW.md) · [Team MCP](TEAM-MCP.en.md) · [Hosted client work](https://github.com/ZoriyAI/Robot-System/issues/164)

Use the outside-review role when a second machine needs to read a deliberately shared task. The reviewer gets the task title and description by full ID, plus instructions and skills from a separate approved profile. The ordinary team queue and memory stay in the team workspace. The operator can withdraw the task's access in Studio.

## Prepare the Service Node in Viewfinder Studio

1. Pause the workers, wait for active work to finish, and select **Stop services**. In **Share a task with an outside reviewer**, select **Enable outside review**. Start the Service Node again.
2. When adding a task, review its title and description. Select **Allow an outside reviewer to read this title and description** and submit the task. Copy its full ID when Studio confirms that it is available for outside review. The default for every task is team access.
3. Open **Share a task with an outside reviewer** again. Enter the task ID and select **Check outside access**. When the reviewer has access, Studio offers **Withdraw outside access**. The task stays visible to the team after withdrawal. A receipt hash only identifies the content fetched at that time. Clients are responsible for copies they have already fetched.

## Connect the private review route

Use the same pinned agentgateway and trusted issuer setup as Team MCP. Put the settings in an owner-only directory. With a separate gateway, use the Service Node's `service.json`, its current `api-tokens.json` manifest, and just `cloud-reviewer.key` for this route. Set `task_port` in the gateway copy of `service.json` to the loopback end of the existing private connection to the native queue.

The example includes only the outside profile. The published [example profile](../examples/cloud-review-profile) has its own instructions, skill and SHA‑256 manifest. If you also serve regular team roles from the same gateway, use a different regular `profile` and list every planned role explicitly.

~~~json
{
  "gateway_binary": "/private/agentgateway-linux-amd64",
  "service_state": "/private/review-queue-credentials",
  "cloud_profile": "/path/to/Robot-System/examples/cloud-review-profile",
  "issuer": "https://identity.example.org",
  "audience": "robot-system-cloud-review",
  "jwks": "/private/issuer-public-keys.json",
  "listen_port": 39367,
  "roles": ["cloud-reviewer"]
}
~~~

~~~sh
python3 -B -m model_server.team_mcp_node /private/cloud-review.json --check
python3 -B -m model_server.team_mcp_node /private/cloud-review.json
~~~

Issue a short-lived JWT with the configured issuer, audience and project. Set both `role` and `sub` to `cloud-reviewer`. Use the role address printed by `--check`. A client on a remote machine can connect to its own loopback end of a protected SSH channel. For a controlled test, the home machine can open a reverse forward to a rented host it already trusts.

~~~sh
ssh -NT -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes \
  -R 127.0.0.1:39367:127.0.0.1:39367 reviewer-host.example.org
~~~

In that example the client on the rented machine uses `http://127.0.0.1:39367/mcp/cloud-reviewer`. It presents the JWT over that private connection. Its catalog contains `cluster_instructions`, `skills_list`, `skills_read` and `cloud_task_read`. Give it only the full ID of the approved task. Check the returned ID and SHA‑256 against the evidence it reports.

For reproducibility, the receipt digest hashes a UTF‑8 JSON object with keys `task_id`, `title`, `description`, sorted keys, compact separators and unescaped Unicode. The native grant uses only the project's outside-review tag. The queue interprets multiple allowed tags as alternatives, so the ordinary project tag belongs only on the regular team role grant. [Task Orchestrator scope rules](https://github.com/jpicklyk/task-orchestrator/wiki/api-rest#3-scope-filtering)

## What was verified

An MCP client on the existing Vultr machine connected through an outbound SSH tunnel to a pinned Team MCP gateway and the native Ubuntu QEMU queue. It read one approved task and matched the instruction, skill and task hashes. A private task, random task ID, foreign project and expired token were refused. After the operator withdrew access from the Russian phone layout, the same valid token also received a refusal for the previously shared ID. The operator could still read both tasks at their original IDs. The gateway had one scoped native key.

The first series of client checks took **10.737 s**. This includes the catalog, profile, task and refusal checks on this specific connection. [English Studio capture](assets/studio-cloud-review.en.png) · [Native test record](CLOUD-REVIEW-RESULTS.json)

## Limit the token to one task

Add `"require_cloud_task_claim": true` to the gateway settings and restart the private Team MCP listener. The `--check` result reports that the claim is required. In Studio, check the selected task and open **Claims for a one-task token**. Copy the fields into the trusted issuer's configuration for that token. The issuer adds `iss`, `aud`, a short-lived `exp` and its signature. The value of the signed `task_id` must be the full ID supplied to `cloud_task_read`.

The gateway checks the signed task ID against the request. The native queue also checks that the operator currently allows outside access. With the setting omitted or false, a role token can read any approved task when given its full ID. Use the single-task mode for invitations assigned to individual reviews.

A Vultr client tested two separately approved task IDs and two signed tokens. Each token succeeded on its assigned ID and was refused on the other. Missing and invalid task claims, an expired token and another project were also refused. After Studio withdrew access to one task, its token lost access and the other token still read its own task. The first set of checks took **10.267 s** over the private SSH connection. [Studio screen](assets/studio-cloud-task-token.en.png) · [Verification record](CLOUD-TASK-TOKENS-RESULTS.json) · [Agentgateway request policy](https://agentgateway.dev/docs/standalone/latest/reference/cel/variables/#when-mcp-is-available)

## Receive a report on the same task

Use the task-bound route above. In Studio, stop the Service Node, open **Receive outside reviews**, select **Enable outside reports**, then start the Service Node again. Add `"allow_cloud_review_proposals": true` to the existing Team MCP configuration and restart its private listener. A gateway maintained on a separate machine needs the scoped `cloud-review-proposals.key` in the same private state directory as the outside reader key and the verified queue manifest. Use the approved profile and keep the read-only configuration for invitations that only need task context.

1. The reviewer opens the assigned task with `cloud_task_read` and uses the returned `sha256` as `task_sha256`.
2. To send a report, call `cloud_review_submit` with the same `task_id`, a new UUID in `submission_id`, a short `summary` and up to six short `evidence` lines. Preserve the UUID and the report text when retrying. The response contains the receipt ID, SHA-256 and disposition. If the task text has changed, read it again and review the change before submitting.
3. In Studio enter the task ID, select **Check outside access**, then **Read outside reports**. Expand **Evidence and report hash**. The operator can retrieve this report after closing the review invitation.

The native grant is scoped to the outside-review tag and allows notes. The gateway allows a single typed report tool for that grant. The original task's stage remains under the internal team’s control. For one task and submission UUID, the queue preserves the first accepted report. The list in Studio shows up to six reports per request and indicates when there may be more.

In the private QEMU and Vultr trial, the first submission and an identical retry returned the same receipt. A conflicting retry, stale task text, wrong task and expired token were refused. The same signed token could no longer submit after withdrawal in Studio. The operator reopened the one saved report with its original SHA-256 after restarting the native queue. [Studio screen](assets/studio-cloud-proposals.en.png) · [Native test record](CLOUD-PROPOSALS-RESULTS.json)

## Issue a token for one report ID

For individual invitations, add `"require_cloud_submission_claim": true` alongside `"require_cloud_task_claim": true` and `"allow_cloud_review_proposals": true`. Check the settings with the Team MCP `--check` command, then restart the private gateway. The check reports `cloud_submission_claim_required: true`.

In Studio select the task, check outside access, open **Claims for a one-task token** and select **Prepare one report ID**. Copy the fields to your trusted issuer, which adds audience, expiration and signature. Give the reviewer the assigned task ID and the exact report ID so it can use the approved `signed-outside-review` skill. Keep the same ID and evidence when retrying the same report. Provide read-only invitations without the report claim when the reviewer just needs the task.

The gateway applies the report claim to `cloud_review_submit`. The queue checks current task approval at the time it writes the note. Withdrawing access in Studio closes submissions for that task. Saved reports are available to the operator.

In the private Vultr trial, the claim prepared in Studio authorized one report ID. A different ID was refused before and after submission, and the same ID gave the same SHA-256 on retry. Tokens with missing or malformed report IDs could still read the approved task, and their submission calls were refused. [Studio screen](assets/studio-signed-invitation.en.png) · [Native test record](CLOUD-SIGNED-INVITATION-RESULTS.json)

## Use an invitation with a Bot Node

Run the adapter on the same machine as the bot. Install the repository's pinned MCP dependencies and make its Python modules available to the client. Use the signed report invitation above, save the credential in an owner-only file with mode `0600`, and pass its path to the adapter. The credential belongs to the process running the adapter. The model sees the assigned task, its approved skill and the two review tools. Keep the private SSH forward open and start a fresh adapter process for each new invitation.

In the ZeroClaw configuration add the server, bundle and assigned risk profile. Give a dedicated agent the bundle and risk profile and select your existing model provider. The agent's first instruction can be **Read your assigned review through MCP and return a concise report.**

~~~toml
[[mcp.servers]]
name = "outside"
command = "/path/to/robot-system-mcp-venv/bin/python"
args = ["-B", "-m", "model_server.outside_review_bot", "--endpoint", "http://127.0.0.1:39367/mcp/cloud-reviewer", "--token-file", "/private/review.jwt"]

[mcp_bundles.outside]
servers = ["outside"]

[risk_profiles.outside-review]
level = "supervised"
workspace_only = true
allowed_tools = ["outside__read_outside_assignment", "outside__submit_outside_report"]
auto_approve = ["outside__read_outside_assignment", "outside__submit_outside_report"]
~~~

In the live trial, ZeroClaw 0.9.0 with Qwen3-4B on Vultr reviewed a four-check release fixture in **79.844 s**. It held publication because the Ubuntu device API timed out, produced a native note and repeated its exact receipt digest in the final reply. Studio reopened it after withdrawing the invitation. [Live report](OUTSIDE-REVIEW-BOT-RESULTS.json) · [Studio screen](assets/studio-outside-review-bot.en.png) · [ZeroClaw MCP v0.9.0](https://github.com/zeroclaw-labs/zeroclaw/blob/v0.9.0/docs/book/src/tools/mcp.md)

## Hosted clients and the next verification

- In Grok chat, open **Connectors → New Connector → Custom**. Grok needs an Internet-reachable MCP URL. Use a dedicated HTTPS endpoint for the outside-review profile and check the available sign-in flow on the selected account. [Grok connectors](https://docs.grok.com/grok/connectors#custom-mcp-connectors)
- In Grok Bot desktop, open **Connect apps → Add a custom connector → Remote HTTPS**. Grok Bot supports Streamable HTTP, OAuth and an Authorization header. An initial test can use a short-lived bearer token for one task and one report. Set reusable instructions as a skill or expose the approved skill through a tool. [Grok Bot setup](https://docs.grok.com/grok-bot/computer-and-apps#connect-an-app) · [MCP authentication and tools](https://docs.grok.com/grok-bot/mcp)
- For background checks, Grok Bot supports scheduled and webhook-triggered routines. Start by verifying a real manual tool call and the report SHA-256 in Studio. Then verify that the routine calls the connector and returns the assigned task ID and SHA-256. A successful webhook response confirms receipt of the trigger. [Routine triggers](https://docs.grok.com/grok-bot/routine-triggers)

ZeroClaw passed the private SSH trial. Grok on a phone discovered five tools, read the synthetic task and submitted the expected HOLD on a device-check timeout. The native queue returned the same receipt SHA-256 reported by the client. A scheduled read later returned the original task and SHA-256 without another submission. Persistent team access, Kimi Hosted Agents and Gemini Managed Agents have separate acceptance. [Mobile Grok receipt](GROK-MCP-PHONE-RESULTS.json) · [Kimi Hosted Agents](https://platform.kimi.ai/docs/hosted-agents/mcp) · [Gemini Managed Agents](https://blog.google/innovation-and-ai/technology/developers-tools/expanding-managed-agents-gemini-api/) · [Acceptance](https://github.com/ZoriyAI/Robot-System/issues/164)

## Check discovery and scheduled reads

The temporary JSON bridge used during the first phone test returned HTTP 400 to the resource and prompt catalogs it advertised. The review connector now uses the pinned MCP SDK, exposes the stable name `robot-system-review`, answers both catalogs, and returns JSON-RPC `-32601` for an unsupported method. `tools/list` gives the exact names clients can call. [Protocol and live checks](GROK-MCP-DISCOVERY-RESULTS.json) · [MCP tool discovery](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#listing-tools)

If Grok reports `namespace not found` in its search, select the installed **Robot-System Review** connector and ask it to call `cloud_task_read` directly with the assigned task ID. Verify that ID and SHA-256 in the reply. For a routine that just checks availability, save that direct read as the action. A successful direct call returns the task digest. The connected Grok client also completed a direct read after the transport update. [Grok Bot tool support](https://docs.grok.com/grok-bot/mcp)

For an isolated test through an HTTPS relay that requires JSON responses, first set up the private signed Team MCP route above, including one task and one report claim. Install the pinned MCP requirements from the release and prepare an owner-only JSON file:

~~~json
{
  "port": 39368,
  "gateway_port": 39367,
  "path": "/mcp/review/<random-invitation-component>",
  "mcp_token": "<signed JWT for the assigned review>",
  "expires": 0,
  "public_origin": "https://review.example.org",
  "tools": ["cloud_task_read"]
}
~~~

Replace the path component with at least 32 random URL-safe characters, set `expires` to a Unix timestamp within 24 hours and within the token lifetime, and set the public origin to the exact address provided by your HTTPS relay. For a catalog with additional approved tools, include their exact names in `tools`. The signed Team MCP route still validates the task and report ID on every call.

~~~sh
chmod 600 /private/review-connector.json
python3 -B -m model_server.review_connector /private/review-connector.json
~~~

Forward HTTPS traffic to the connector’s loopback port and give the intended reviewer the exact invitation URL. Keep the JSON file and URL private. To close the invitation, withdraw its task in Studio. The loopback connector expires separately at the configured time.
