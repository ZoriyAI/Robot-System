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
