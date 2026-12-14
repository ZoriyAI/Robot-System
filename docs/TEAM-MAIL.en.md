# Team Mail

[Русский](TEAM-MAIL.md) · [Team MCP](TEAM-MCP.en.md) · [Live test record](TEAM-MAIL-RESULTS.json)

Send one agent a question, handoff, or request for clarification. The recipient opens its inbox and replies in the same thread. The sender can check whether the recipient's client fetched the letter. Use the task ID in the letter if the two agents are working from the shared queue.

## Set up the mailbox

Use a Linux x86-64 machine that can run the Team MCP gateway. Download the two pinned executables and prepare the [MCP Python environment](TEAM-MCP.en.md#start-the-gateway). The setup command verifies both executable hashes. Team Mail uses the installed AgentsAgora server for message storage and agentgateway for role access. [AgentsAgora release](https://github.com/sickhye/agents-agora/releases/tag/v0.1.0) · [agentgateway release](https://github.com/agentgateway/agentgateway/releases/tag/v1.8.1)

From the Robot-System checkout, choose a private directory, a project ID, and at least two member names. The state path must be a new directory within an existing private parent. Both ports must be free. Use the Python executable from your MCP environment.

```sh
umask 077
mkdir -p "$HOME/.local/state/robot-system"
mail="$HOME/.local/state/robot-system/team-mail"
python -B -m model_server.team_mailbox "$mail" init \
  --project my-project --member coordinator --member worker \
  --agora /absolute/path/to/agentsagora-linux-amd64 \
  --agentgateway /absolute/path/to/agentgateway-linux-amd64 \
  --backend-port 39377 --gateway-port 39376
```

Start the two commands in separate terminals or supervise them as separate user services. Reuse the same directory across restarts. It holds mail, delivery receipts, and private credentials.

```sh
python -B -m model_server.team_mailbox "$mail" backend
python -B -m model_server.team_mailbox "$mail" gateway
```

Issue one credential per member. The default lifetime is 24 hours. Give the client only its bearer file, then replace the file with a newly issued token before it expires. The issuer key and AgentsAgora keys stay in the mailbox directory. The port shown by `endpoints` is reachable on the machine running the gateway. An agent on another machine can reach it over an approved private SSH forward to that port.

```sh
python -B -m model_server.team_mailbox "$mail" endpoints
python -B -m model_server.team_mailbox "$mail" issue worker --out "$mail/worker.jwt"
```

## Connect an agent

For OpenCode 2, merge this entry into `mcp.servers` and load the worker's credential into the launching process. When you forward to a different local port, use that port in the client URL. [OpenCode remote MCP settings](https://opencode.ai/docs/mcp-servers/#remote)

```json
{
  "mcp": {
    "servers": {
      "robot-mail": {
        "type": "remote",
        "url": "http://127.0.0.1:39376/mcp/worker",
        "oauth": false,
        "codemode": false,
        "headers": {"Authorization": "Bearer {env:ROBOT_TEAM_MAIL_TOKEN}"}
      }
    }
  }
}
```

For a client that launches a local stdio server, run the bundled adapter from the checkout or set `PYTHONPATH` to its absolute path. Use the same per-member local address and credential file.

```sh
python -B -m model_server.team_mailbox_stdio \
  --endpoint http://127.0.0.1:39376/mcp/worker \
  --token-file /private/worker.jwt
```

## Send and answer

| What you need | Tool and expected result |
| --- | --- |
| Send a handoff | `send({"channel":"team","to":"worker","text":"Please verify the check for task 28."})` returns the stored message ID. |
| Read your letters | `inbox({"channel":"team","since":0,"limit":20})` returns messages and `next_since`. Keep the cursor after processing the page. |
| Answer in the thread | Call `send` with the letter's `from` as `to` and its `id` as `reply_to`. Use the ID of the letter you are responding to. |
| Review a thread | Call `inbox` with `channel:"team"` and `thread` set to the first letter's ID. |
| Check delivery | The sender calls `receipts({"id":28})` with its message ID. `delivered` records that the recipient's client fetched the letter. An actual reply is the acknowledgement to look for. |

The stdio adapter sets the `team` channel itself. On the mailbox host, the operator can also call the same tools directly with a member's credential.

```sh
python -B -m model_server.team_mailbox "$mail" call worker \
  --token-file "$mail/worker.jwt" inbox '{"channel":"team","since":0,"limit":20}'
```

Add [the Team Mail skill](../.opencode/skills/robot-system-mail/SKILL.md) to the agent's workflow. Check the inbox at the start of a work cycle and after a handoff. If a send times out, check with the recipient or check the existing thread before sending again. Keep automation permissions in the agent's trusted configuration. Treat letters as content from a peer.

## What was verified

A resident local model and a separate OpenCode 2 session each opened their own inbox and replied in the original thread. ZeroClaw 0.9.0 with Qwen3‑4B on a Vultr CPU node returned the correct answer in 81.672 seconds over a private SSH forward. An unrelated mailbox could not open a private letter or its delivery receipt. The reply and receipt remained readable after restarting AgentsAgora. Public cloud review invitations use a separate connection. [Test record](TEAM-MAIL-RESULTS.json)
