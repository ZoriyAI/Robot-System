# Use Main Server MCP with OpenCode

[Русский](CLUSTER-MCP.md) · [Main and Node setup](CLUSTER-QUICKSTART.en.md)

Use the skill when OpenCode needs to find a ready model, check whether a measured context fits, or explain a proposed deployment. The inference gateway serves model requests. The stdio MCP connection gives the agent a separate way to inspect Main safely.

| MCP tool | What Main provides |
| --- | --- |
| `cluster_status` | Attached Nodes, ready model IDs, observed context windows and whether there is a waiting request. |
| `check_context` | Whether the measured input plus requested output fits a ready Node for the specified model. |
| `plan_placement` | A dry run against the deployment and node snapshot selected by the operator. |

## Connect it

1. Deploy a Node and start the gateway using the [cluster runbook](CLUSTER-QUICKSTART.en.md). Add `"status_key_file": "status.key"` to its configuration. Create that file with an owner-only, distinct random credential. The inference client key and Node credentials have separate roles.
2. Use Python 3.12 and install the validated MCP requirements into a virtual environment from the project checkout.
3. Put the following entry in OpenCode project configuration. Replace 18790 with the Main gateway port. Provide absolute paths applicable to the local computer.

```json
{
  "mcp": {
    "robot-system-main": {
      "type": "local",
      "cwd": "/absolute/path/to/Robot-System",
      "command": [
        "/absolute/path/to/venv/bin/python", "-B", "-m", "model_server.cluster_mcp",
        "--port", "18790", "--status-key-file", "/absolute/path/to/status.key"
      ],
      "enabled": true
    }
  }
}
```

The skill is in `.opencode/skills/robot-system-main/SKILL.md`. OpenCode discovers it from the project checkout. For another project, copy that folder into the project's `.opencode/skills`. Run `opencode mcp list` to check the connection and `opencode debug skill` to verify discovery. Start with “Use the Robot-System Main skill and tell me which ready Nodes and observed context windows Main reports.” [Local MCP setup in OpenCode V1](https://opencode.ai/v1/docs/mcp-servers/#local) · [Agent skill discovery](https://opencode.ai/v1/docs/skills/)

For placement, append `--placement-inventory` and an absolute path to the operator's approved inventory JSON. Use the schema illustrated by [the placement fixture](CLUSTER-PLACEMENT-EXAMPLE.json). Real reports include their observation timestamps. Main refuses stale reports. This tool produces a plan without deploying anything.

## Direction for a larger OpenCode plugin

The first release provides a shared Main connection and a compact skill. Diagnostics, deployment planning and architect reviews can share this connection while keeping their different permissions visible. Start architect delegation with a registered read-only reviewer, an idempotent task ID, a deadline, a bounded result and a concrete evidence check. Main keeps authority over Node mutations. Add job submission and status only after a real architect-to-reviewer round trip, including expiry or interruption, is demonstrated.

## MCP Node

For an agent on another machine that also needs the authenticated task queue, connect a role through [Team MCP](TEAM-MCP.en.md).

The first launch on Ubuntu 24.04 x86-64 needs Python 3.12, its `python3.12-venv` package, OpenSSL, and access to GitHub and PyPI for verified dependencies. You can start the Node and connect clients before loading a model. Share the key only with the intended client.

The first download and connection check took 143.682 seconds in the isolated Ubuntu guest with 2 vCPUs and 4 GiB of RAM. The installed gateway and virtual environment stay in Studio's private workspace for the next launch.

In Viewfinder Studio, open **Setup → MCP Node → Start MCP Node**. Studio prepares a local Main, verifies the gateway download and starts a private connection on this computer. The connection check reads the published instructions, reads the active skills and asks Main for its nodes. The panel displays the profile revision, number of connected skills and number of ready nodes.

Copy the MCP address from the panel, then use **Copy access key**. The key grants the cluster-reviewer profile and expires after eight hours. Select your project's MCP configuration and pass the key in the Authorization header. Keep the key in the client's local environment.

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "robot-system-node": {
        "type": "remote",
        "url": "http://127.0.0.1:18791/mcp",
        "oauth": false,
        "headers": { "Authorization": "Bearer {env:ROBOT_SYSTEM_MCP_KEY}" }
      }
    }
  }
}
```

Use the address printed by Studio in place of the example. This is the OpenCode 2 configuration shape. The MCP Node also accepts a standard Streamable HTTP MCP client. In a fresh session, ask the agent to call `cluster_instructions`, list skills with `skills_list` and read the version it will use through `skills_read`. The tools return the revision and SHA-256 for a matching readback. Use **Check connection** after attaching a new Model Node to Main. [OpenCode 2 remote MCP](https://opencode.ai/docs/mcp-servers/#remote)

### Use the same mode without Studio

Prepare the pinned [agentgateway 1.8.1 Linux x86-64 binary](https://github.com/agentgateway/agentgateway/releases/tag/v1.8.1) and install the pinned MCP wheel lock in a Python 3.12 virtual environment. The mode verifies the executable bytes before startup. Use a Main status credential, a profile directory and this application's own trusted JWT issuer and public JWKS. Paths are relative to the configuration file.

```json
{
  "gateway_binary": "agentgateway-linux-amd64",
  "profile": "approved-profile",
  "main_port": 18790,
  "main_status_key": "main-status.key",
  "port": 18791,
  "issuer": "https://issuer.example.org/",
  "audience": "robot-system-mcp",
  "jwks": "verification-keys.json"
}
```

Prepare the approved profile with `AGENTS.md`, `skills/<name>/SKILL.md` and `manifest.json`. The manifest has `schema_version: 1`, `project`, `role`, `revision`, `instructions_sha256` and an array `skills` with `name`, `revision` and `sha256` for each skill. Compute the SHA-256 values from the actual files. One profile contains one active revision of each selected skill. Restart the mode when activating a different manifest.

```sh
python3.12 -m venv .venv-mcp
.venv-mcp/bin/pip install --require-hashes --only-binary :all: -r requirements-mcp-linux-x86_64.lock
.venv-mcp/bin/python -B -m model_server.mcp_node ./node.json --check
.venv-mcp/bin/python -B -m model_server.mcp_node ./node.json
```

Tokens carry the matching `project` and `role`. A token with `cluster_read: true` also gets `cluster_status` and `check_context`. The mode binds the MCP port to loopback. Agent enrollment over public HTTPS, dispatch into a shared team queue and cloud wakeups are tracked as subsequent cluster capabilities. [Local verification](CLUSTER-MCP-NODE-RESULTS.json)
