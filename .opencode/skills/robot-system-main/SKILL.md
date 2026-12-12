---
name: robot-system-main
description: Use Robot-System Main Server MCP from OpenCode to inspect local model nodes, validate a measured context budget, or dry-run placement of a model package.
---

# Robot-System Main

Use `cluster_status` to see the authoritative ready Nodes, model versions, observed context windows, and whether Main has a request waiting. A Node with `ready: false` cannot receive new requests. An unknown window means the gateway has no confirmed capacity for that Node.

Use `check_context` when the client or a previous Main response provides a measured input token count. Include the requested output allowance. Do not substitute a count of characters, words, or guessed tokens. Explain whether a ready Node can fit the request and retain the selected model and conversation history unless the user changes them.

Use `plan_placement` for the operator-selected deployment and resource snapshot. Explain refusal reasons such as stale reports, RAM, disk or an engine mismatch. Describe the result as a plan. A plan does not reserve a Node, transfer weights, or activate a model.

Use the gateway's configured model ID for inference. If a request failed after streaming began, show the interruption and let the user choose whether to make a new request. Keep admin and gateway credentials in their configured local files.
