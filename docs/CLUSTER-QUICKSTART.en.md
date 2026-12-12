# Deploy a model from Main to a Node

[Русский](CLUSTER-QUICKSTART.md) · [Cluster architecture](MODEL-CLUSTER.en.md) · [Live evidence](CLUSTER-NODE32-RESULTS.json)

Use Main to keep one verified source for model weights. Attach a Node, let Main check its RAM and disk, and send the approved model. The client uses the gateway address while the Node runs inference.

[![Live Model Server Node with Qwen3.8 27B active and memory details visible](assets/cluster-node32.en.png)](assets/cluster-node32.en.gif)

[Watch the live panel GIF](assets/cluster-node32.en.gif). It shows the active model, the memory readback and requests handled by this Node.

[Watch Main route requests and handle failures](assets/cluster-flow.en.gif). Node 01 uses the live test numbers. Nodes 02 and 03 illustrate a cluster with more replicas.

## 1. Put the model on Main

Run these commands on the Main computer from the Robot-System checkout. Start with an existing GGUF that you have permission to use. For this runbook choose one GGUF file.

```bash
umask 077
mkdir -p cluster
read -r -p 'Path to a local GGUF: ' gguf
python3 -B - "$gguf" > cluster/package.json <<'PY'
from hashlib import file_digest
from pathlib import Path
import json
import sys

path = Path(sys.argv[1])
with path.open("rb") as source:
    sha = file_digest(source, "sha256").hexdigest()
print(json.dumps({"id": "example-model", "blobs": [
    {"name": "model.gguf", "bytes": path.stat().st_size, "sha256": sha}
]}))
PY
python3 -B -m model_server.cluster_store ingest cluster/package.json "$gguf" cluster/datastore
```

Wait for `files_verified`. Main now holds the GGUF by SHA-256 and a ready manifest under `cluster/datastore/manifests`. If you obtained an official SHA-256 with the file, compare it with the value in `cluster/package.json` before ingesting. Keep the manifest digest for the next steps.

## 2. Start an empty Node

Use x86‑64 Ubuntu in a VM and the [verified Ubuntu cloud image](MODEL-SERVER.md#try-it-on-your-computer). For local QEMU/KVM, leave at least 8 GiB of memory beyond the 32 GiB allocated to the VM. A 48 GiB sparse disk held the weights and guest system in this example. Actual space use grows as files are written.

```bash
python3 -B install.py model-server --ram-gib 32 --vcpus 6 --disk-gib 48 \
  --vm-name robot-cluster-node --ubuntu-image /path/to/noble-minimal-cloudimg-amd64.img --run
```

Wait for **SSH identity verified** and the **Model Server address**. Keep this command running. On the same computer it creates a trusted loopback tunnel. For a separate computer, [establish a verified SSH tunnel](MODEL-SERVER.md#set-up-a-rented-ubuntu-vm) and keep the dashboard on guest loopback. There is also a [Workstation profile](MODEL-CLUSTER.en.md#prepare-workstation-guests) for NAT or bridged networking.

In the Node dashboard, verify that the model library is empty on the first run. Save the printed admin-key file path and the port from the Model Server address.

## 3. Let Main deploy the model

On Main, substitute the verified readiness-manifest path and the values from the Node setup. Use the engine build approved for this deployment. The bundled test used `b13171-9dfd06783e12`.

```bash
python3 -B -m model_server.cluster_deploy cluster/datastore \
  cluster/datastore/manifests/example-model-MANIFEST_SHA256.json cluster/main.sqlite3 deploy-01 \
  --node robot-cluster-node --node-port 18788 --admin-key-file /path/to/admin.key \
  --engine-build b13171-9dfd06783e12 --context 8192 --threads 6 --prompt-threads 6 \
  --receipt cluster/deployment.json
```

Main asks the Node for its current RAM and disk budget before reserving it. It then sends the verified artifact, checks the guest's installed manifest, and waits for the engine. A repeat with a new operation ID reuses the same verified installed model. The command reports transferred bytes and the deployment SHA-256, which binds the package, engine and settings. If memory is short, choose a smaller model or context and run placement again. A mismatch in the engine or weights must be resolved before proceeding.

## 4. Connect OpenCode through Main

On Main, keep three credentials separate: the Node dashboard admin key, the Node's OpenAI-compatible client key from its connection panel, and a new gateway client key. Save the Node's client key as `cluster/node.key` and the new gateway key as `cluster/client.key`. Give both files owner-only permissions.

Create `cluster/gateway.json`. Replace the port with the one used by the Node tunnel, and the revision with `deployment_sha256` from `cluster/deployment.json`.

```json
{
  "client_key_file": "client.key",
  "replicas": [
    {
      "node": "robot-cluster-node",
      "model": "example-model",
      "revision": "DEPLOYMENT_SHA256",
      "port": 18788,
      "key_file": "node.key"
    }
  ]
}
```

```bash
python3 -B -m model_server.cluster_gateway cluster/gateway.json --port 18790
```

On the Main computer, configure OpenCode to use `http://127.0.0.1:18790/v1`, the gateway client key and the model ID from the registry. Use a verified SSH tunnel to reach the Main loopback address from another computer. [Set up a custom OpenCode provider](https://opencode.ai/docs/providers/#custom)

## 5. Confirm the result

- **Main** — confirmed manifest, selected node, transferred bytes and deployment receipt.
- **Node** — model name in **Active model**, memory within the engine's limit, and a completed entry in **Recent client requests**.
- **OpenCode** — wait for the model to appear in the gateway's `GET /v1/models` after activation, then send a real prompt and check for visible text. The gateway can return `503 no_ready_replica` while the only Node is switching.
- **Network** — check guest DNS and an external HTTPS request separately from the model endpoint. The test verified this in QEMU/KVM NAT.
- **Recovery** — keep Main and Node storage. If an operation stops, inspect the node state before trying a fresh operation ID. The command checks an existing model's manifest and reuses it when it matches.

The first deployment used one local 32 GiB KVM Node and Qwen3.8 27B Q4_K_M at 8192 context. Automated enrollment beyond the trusted tunnel, a second 32 GiB Node, and remote failover are separate acceptance steps. See [timings and assistant task results](CLUSTER-NODE32-RESULTS.json).

## Change a Node while the cluster is serving

Main owns the desired deployment. Plan a change against the Node's latest capacity and the requested context. With replicas already serving, keep one verified replica available, remove the chosen Node from new routing, and let its current stream finish. With a single Node, schedule the brief interruption before switching it. Apply the change, verify the model and engine, warm it up, and send a probe before putting it back into service. Keep the previous verified configuration for rollback. The live run checked repeated activation and cached re-deployment on one Node. A coordinated rolling change across separate hosts is a later acceptance scenario.

Main preserves each stream's selected Node. If it loses a stream after dispatch, the client receives an interruption and chooses whether to start a new request. When there is no eligible replica, wait for the catalogue to show recovery before sending work.

In the live test, a full OpenCode Build request contained 16,531 input tokens and the 8,192-token deployment rejected it. Main can report the exact input and context limits. Budget tool descriptions, history, and output as part of the selected deployment. For short prompts choose a compact OpenCode client profile. For a long request use an explicitly configured larger-context deployment after Main confirms capacity. [OpenCode V1 agent profiles](https://opencode.ai/v1/docs/agents/)

[Connect Main MCP and the OpenCode skill](CLUSTER-MCP.en.md) to give the client read-only access to these decisions.
