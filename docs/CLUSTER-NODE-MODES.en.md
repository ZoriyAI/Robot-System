# Choose a cluster Node workflow

[Русский](CLUSTER-NODE-MODES.md) · [Cluster setup](MODEL-CLUSTER.en.md) · [Public roadmap](PUBLIC-ROADMAP.en.md)

Use **Model Server** when OpenCode or another client needs an inference endpoint. Choose **Bot Node** when a user needs an assistant with a role, a skill and selected read-only Main tools. Main can manage both roles in the same cluster. Pause, queueing, standby and placement apply to how Main sends work to those roles.

## Workflows and acceptance tests

| When this helps | What you do in Main | What to verify | Status |
| --- | --- | --- | --- |
| A team needs one queue and project notes. | Launch Service Node in Studio, create a task, and assign distinct keys to the agents. | Two clients competing for the same task should produce one claim holder. Verify notes through a separate session after restart. | [Service Node test](SERVICE-NODE-RESULTS.json) |
| Several agents need the same instructions and skill version. | Start MCP Node in Studio and issue a profile access key. | Both profiles read the approved bytes; Main status depends on their permissions. | [Verified on Linux](CLUSTER-MCP-NODE-RESULTS.json) |
| You use several models and want one OpenCode connection. | Attach each Model Server by IP after checking its SSH fingerprint. Use the same Main API address for all selected models. | A home Node and a cloud Node answer through one Main. The outgoing SSH channel recovers while the home model stays ready. | [Verified on home and Vultr](MAIN-PANEL-BOT-NODE-RESULTS.json) |
| You need an assistant to inspect the fleet or a release. | Add a Bot Node, select ZeroClaw and a role, and open its chat. | A real bot turn runs the read-only MCP tool and cites both live model IDs. When reinstalling, verify the instruction hashes and the same pairing. | [Verified on Vultr](MAIN-PANEL-BOT-NODE-RESULTS.json) |
| You want to service one machine while a reply is in progress. | Pause the Node, wait for active requests to finish, then resume after maintenance. | The original reply completes, the pause survives a Main restart, and the other model stays available. | [Verified on home and Vultr](CLUSTER-NODE-MAINTENANCE-RESULTS.json) |
| You need to leave a long job running and return to its result. | Queue a prompt for a chosen Node and model. Open the saved receipt later. | A waiting job survives closing the tab and restarting Main. If a dispatched reply disappears after a link break, the receipt shows that the outcome is unknown. | [Verified on home and Vultr](CLUSTER-BACKGROUND-JOBS-RESULTS.json) |
| You want to tell a supporter why Main refuses a Node. | Read the reason on its card or download a diagnostic report with aliases. | Main distinguishes a paused Node from one it failed to reach. The JSON contains observed times and omits credentials, addresses, raw identifiers and prompts. | [Verified on home and Vultr](CLUSTER-DIAGNOSTICS-RESULTS.json) |
| You need a model to stay available when a machine goes offline. | Choose a primary and a standby for the exact same deployment. | A new request reaches standby when the primary is offline. A partial response remains attached to its original upstream. | [Planned in #131](https://github.com/ZoriyAI/Robot-System/issues/131) |
| You are tired of uploading the same GGUF to every Node. | Choose weights already registered on Main and a destination. Inspect missing bytes, memory and storage before copying. | A broken transfer resumes from verified staging. Deploying from an intact cache sends zero model bytes. | [Planned in #132](https://github.com/ZoriyAI/Robot-System/issues/132) |
| You handle sensitive work or budget cloud use. | Choose local-only placement for a private job. Permit a named cloud destination when the task can use it. | An unavailable home worker sends zero cloud requests for a local-only job. An explicitly eligible request reaches the named cloud worker. Billing estimates use operator-provided inputs. | [Local placement verified](CLUSTER-LOCAL-PLACEMENT-RESULTS.json). [Cloud estimate tracked in #134](https://github.com/ZoriyAI/Robot-System/issues/134) |
| You are moving an installation or preparing for a Main failure. | Make a verified registry snapshot, check the destination and choose which Main becomes authoritative. | The replacement uses matching model manifests and exactly one Main can manage the Nodes after the move. | [Planned within #107](https://github.com/ZoriyAI/Robot-System/issues/107) |

## What Main controls

Main keeps deployment identity, current readiness and the operator's scheduling choices. A Node contributes its observed resources and model state. Keep the OpenCode inference key, the Main operator key, Node credentials and read-only MCP status access separate. Tooling for a bot starts with an explicit allowlist. SSH failure can temporarily make a Node unavailable. A background receipt distinguishes a task that remains queued from a dispatched task whose result is unknown.

For the next releases, measure hands-on steps and time to a usable result. Standby needs two independent matching replicas, verified model distribution needs byte counters and interruption tests, and local placement must show zero cloud calls for its protected workload.
