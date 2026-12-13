# Model Server cluster

[Русский](MODEL-CLUSTER.md) · [Interactive preview](https://zoriyai.github.io/Robot-System/#model-cluster) · [Placement and storage evidence](CLUSTER-PREVIEW-RESULTS.json)

[Deploy from Main to one real Node](CLUSTER-QUICKSTART.en.md) · [32 GiB KVM observations](CLUSTER-NODE32-RESULTS.json)

The **Server** is the management center. It owns the model registry, node inventory, datastores, placement history and the OpenCode endpoint. A **Node** is an execution host. It reports resources, pulls the approved package, checks it locally and runs its active model. Each workload starts with a CPU GGUF and an explicit context size.

| Problem | What the center provides |
| --- | --- |
| OpenCode needs a different address for each machine | One provider address publishes all ready deployments. |
| A large download consumes disk and still fails to fit in memory | Check estimated RAM and missing bytes against the selected node before transfer. |
| Different machines have duplicate copies of the same file | A digest identifies each blob. A verified local copy can be reused. |
| Multiple users wait for the same model | Give one deployment multiple ready replicas and dispatch new requests to a healthy replica with room. |
| Operators have to remember which machines and versions are active | Show node health, model revisions, tasks, disk and memory in one inventory. |
| Moving to another machine means downloading all weights again | Transfer the signed catalog and reconcile verified destination blobs by digest. |
| A failed transfer, damaged file, or interrupted request gives no clear next action | Show the stage and failure reason. Keep distinct verification, activation and request histories. |

The center’s inventory takes inspiration from vCenter’s cluster, host, and datastore views. A Robot-System deployment uses its own protocol and on-disk format. [vSphere inventory reference](https://developer.broadcom.com/xapis/vsphere-automation-api/latest/vcenter/)

[Implementation tracker and acceptance](https://github.com/ZoriyAI/Robot-System/issues/107)

## Placement and the client endpoint

1. Record the model ID, ordered artifacts, byte lengths, SHA‑256 values, license, engine build, context and cache shape. One deployment version identifies that combination.
2. Evaluate the node’s latest report. Show each gate, estimated process memory, required local disk for missing data, and an alternate node when the selected machine is unsuitable.
3. A real deployment will make a transactional reservation under the controller’s current generation. The node rechecks memory and disk on receipt and again before loading. It pulls missing files into staging, finalizes each after size and SHA‑256 verification, then starts the engine and warms it up. The release preview covers the read-only plan and the local file transitions.
4. Publish ready deployments through `GET /v1/models` and route `POST /v1/chat/completions`. Replicas share a public model ID when the artifact set and runtime settings match. Start with least in-flight requests, bounded queue capacity and stable tie breaking. A request holds one upstream for its entire stream. Draining excludes new work and allows existing work to finish within its limit. Rerouting a failed call is safe only when the controller can establish that it was never dispatched. A lost stream returns the actual failure.
5. OpenCode uses one server address and its client credential. The center exports the ready catalog in the supported provider format. Each replica needs enough resources for its full model and context. Replicating a deployment increases concurrent capacity. Dividing one model across machines is a separate distributed inference design. [OpenCode providers](https://opencode.ai/docs/providers/#custom) · [llama.cpp server API](https://github.com/ggml-org/llama.cpp/blob/b13171/tools/server/README.md)

## Robot-System Datastore

The target is a dedicated Robot-System model filesystem on a separate volume. Its format owns model indexes, ordered object ranges, immutable blobs, free-space accounting, and recovery metadata. The first experiment creates a regular-file image with a 4 KiB superblock region, a versioned canonical index with SHA‑256, and individually checked blobs starting on 4 KiB boundaries. It commits the superblock after syncing the body. Reopening validates the index, every payload and the total length.

The portable sync demonstration uses explicit local directories as a transport fixture. It resumes partial files, rejects hash mismatches, publishes a manifest only after every part is verified, and reuses the same model files after changing the source datastore. The dedicated image and local sync are available through the CLI. A mounted filesystem driver, mutable generations, garbage collection and shared write fencing require additional implementation and guest fault tests. The early driver should start with one writer and a read-only mount mode, followed by generation checks, duplicated commit records, offline verification and interruption tests before admitting shared writes.

The registry keeps lifecycle state, audits, leases and indexes in a local SQLite database under the center’s service account. Immutable model contents go on the separate volume. Direct filesystem operations remain owned by the host that mounted it. Multi-host access initially uses node pulls through the authorized service. Backups use a consistent database snapshot, a verified manifest list and independently copied blobs. [SQLite backup API](https://sqlite.org/backup.html)

A dedicated format can reduce unnecessary transfers, preallocated extent lookups and cold-read overhead. Compare replication bytes, resume time, sequential throughput and load-to-readiness on matched disks under QEMU and Workstation. Report CPU decode after readiness as a separate measurement.

The local center prototype persists provisional reservations in SQLite. Two concurrent requests for one node received a single reservation. Replaying the same ID returned the original receipt. A consistent snapshot reopened with both reservations from the placement fixture.

## Move or recover

| Wizard | Preparation | Commit and recovery |
| --- | --- | --- |
| Move a node to another Server | Drain new requests. Save the node’s stable identity and inventory. Verify compatible builds, capacity and locally cached digests against the destination catalog. | Revoke the old membership lease, enroll with a short-lived destination credential, and verify the newly adopted generation. Reuse verified blobs. Leave the node in maintenance if the previous authority cannot be fenced. |
| Move the Server to another machine or location | Export a consistent registry snapshot, model manifests, role configuration and task history. Copy blobs by digest. Restore into a staging Server and verify the plan, disk inventory, and checksums. | Fence the old Server first. Activate one higher controller generation, update the stable endpoint, re-enroll nodes and verify the catalog before serving traffic. Restore an earlier state only through a new fenced handover. |
| Promote a Node to Server | Check remaining RAM, CPU and disk for the management workload. Drain its inference deployment and import the same Server recovery package. Reuse its existing model blobs. | Verify backup readback and the new authority, rotate service credentials, and re-enroll remaining nodes. Optionally add a local Node with its own resource budget after recovery is verified. |

A recovery package includes registry data, deployment policy, aliases, audit history, catalog, and checksum inventory. Credentials are issued anew at the destination. The wizard presents **Check**, **Copy**, **Verify**, and **Switch** with the bytes that remain, site and node names, actor, last error, and next action. Operations use idempotent IDs. Interrupted transfers can resume. Permanent storage changes require a separately selected target in a guest.

Admin, Node, and OpenCode credentials have separate scopes. Node enrollment binds credentials and cluster identity to an expiring invitation. Controller-to-node operations authenticate the current generation and reject stale sessions. Keep prompt and tool arguments out of the operational journal. Drop stale reports from automatic placement. A centralized controller has a recovery procedure and a backed-up registry before a second controller is considered.

The same image was attached to two cold boots of signed Ubuntu in QEMU/KVM. Both guests saw a separate read-only VirtIO disk. Each verified the full image hash, read the index and checked both parts. This tests the block transport and image format. The mount driver is a later stage. [Boot receipts](CLUSTER-PREVIEW-RESULTS.json)

## Prepare Workstation guests

Use the [standard Ubuntu Noble cloud image](https://cloud-images.ubuntu.com/noble/current/) and its matching signed checksum files. Read the local VMnet8 subnet and gateway in Workstation. Choose unused addresses outside the DHCP pool. For example, with subnet `192.168.42.0/24` and gateway `192.168.42.2`, prepare one guest with the following command. Give each additional guest a different name and address.

```bash
python3 -B install.py model-server --hypervisor vmware --vm-name robot-cluster-node \
  --ubuntu-image /path/to/noble-server-cloudimg-amd64.img \
  --guest-ip 192.168.42.11/24 --guest-gateway 192.168.42.2
```

The profile uses NAT and cloud-init assigns the IPv4 address and gateway. Specify `--guest-dns` if your nameserver differs from the gateway. For a direct LAN connection use `--vmware-network bridged` and the settings for your physical LAN. Open the emitted `model-server.vmx` and check in the guest that `ip -4 route show default` lists the chosen gateway, `getent ahostsv4 cloud-images.ubuntu.com` resolves, and `curl -fIsS --max-time 10 https://cloud-images.ubuntu.com/` succeeds. The installer builds the guests. A Workstation boot and the three guest network checks remain to be verified. [VMware networking reference](https://knowledge.broadcom.com/external/article?legacyId=1006480)

## Connect ready replicas

Use the same model ID, weights and runtime settings on the replicas. Forward each authenticated Model Server endpoint to a distinct loopback port on the gateway machine using verified SSH host keys. Create a JSON config with `client_key_file` and a `replicas` array. Each entry contains `node`, `model`, the deployment manifest SHA-256 as `revision`, the forwarded `port`, and `key_file`. Use separate client and worker keys. Key-file paths are relative to the config file. Start `python3 -B -m model_server.cluster_gateway gateway.json` and use `http://127.0.0.1:18790/v1` as the OpenCode base URL. The gateway verifies that each worker advertises its configured model ID. Node enrollment and automatic manifest verification remain separate acceptance steps. [OpenCode provider setup](https://opencode.ai/docs/providers/#custom)

In the local test, two CPU llama.cpp processes finished three streamed requests. The first handled one, and the second handled two, including the request after the first process stopped. OpenCode also reached two separate controlled HTTP workers through one gateway. [Recorded results](CLUSTER-GATEWAY-RESULTS.json)

## Connect a Node by IP from Main

Install Model Server on the Node and activate its model. Verify the Node's SSH host key through its console and store it in a dedicated known-hosts file on Main. Use a separate SSH identity whose authorized key permits forwarding to `127.0.0.1:8788` on the Node. Store the Node's inference key in its own file on Main.

Add an `ssh` object to the gateway replica. Its `port` sibling is the Model Server port on the Node. Relative paths resolve from the gateway configuration file.

```json
{
  "node": "rented-node",
  "model": "qwen3-4b-q4-k-m",
  "revision": "<deployment SHA-256>",
  "port": 8788,
  "key_file": "secrets/node-inference.key",
  "ssh": {
    "host": "203.0.113.10",
    "user": "ubuntu",
    "port": 22,
    "identity_file": "secrets/node-ssh",
    "known_hosts_file": "secrets/node-known-hosts"
  }
}
```

Start Main with `python3 -B -m model_server.cluster_gateway gateway.json`. Main initiates SSH, checks that the worker advertises the configured model and retries a dropped connection. Model Server stays on Node loopback. Clients continue using the same OpenAI API address on Main.

For a bot on the Node, set `ssh.status_port` to a separate loopback port on the Node and configure `status_key_file` on Main. Restrict the authorized SSH key's listener to that port and keep `GatewayPorts no`. Give the bot only the read-only status key. [Main panel and Bot Node](ROADMAP.en.md#main-panel-and-bot-node)

When a bot also needs public documentation, install `requirements-mcp.txt` into its environment and run the Main MCP stdio server with `--public-research`. The option adds public Exa search, page reading and a tool that selects and reads the requested README from its exact GitHub repository. Put source selection and readback in the bot's skill. Use public queries and keep internal cluster details in the Main status tools.

Use `model_availability` to check the selected model before dispatching work. A service that uses the Main client API can read `GET /v1/model-capacity?model=MODEL_ID` with its existing key. The observation is advisory. Main admits each inference request separately. [Agent Node queue behavior](AGENT-NODE.en.md#let-the-queue-wait-for-an-available-model)

### Reproduce the home and cloud case

1. Keep the home model active. On the rented 16 GiB Ubuntu guest, use the compact install, upload Qwen3-4B Q4_K_M and verify its SHA-256. Activate it with 8,192 context tokens, Q8_0 cache and six CPU threads.
2. List the models through Main and send a short request to the cloud model. Confirm the status credential works for `/manage/cluster-status` and receives 401 on the inference routes. On a separate test Main, interrupt its SSH process once. Verify both model IDs return and repeat the request. Observe the home Node throughout.
3. Give the bot the Main skill and the `cluster_status` and `check_context` tools. Ask whether 10,268 input tokens and 256 output tokens fit the home model. The observed limit is 8,192. Check the recorded tool calls alongside the final reply.
4. Ask the bot to search for and read the official llama.cpp server README. Check the URL passed to the reading tool and the cited fact in its answer. [Measured case](CLUSTER-CLOUD-ASSISTANTS-RESULTS.json)

## Add a Node from the Main panel

Configure a separate operator key file and one or more SSH identities on Main. Add this object to the gateway JSON. A clean Main can start with an empty `replicas` array when the panel is enabled.

```json
{
  "node_panel": {
    "operator_key_file": "secrets/operator.key",
    "identities": {"lab-node": "secrets/lab-transport"},
    "provisioning_identities": {"lab-node": "secrets/lab-provisioning"}
  }
}
```

Run the gateway and open `http://127.0.0.1:18790/cluster/`. Open **Add Node**, enter the Node IP, model ID, deployment digest and inference key. Select **Read Node key** and compare the displayed SHA-256 with the Ed25519 fingerprint from the Node console. Paste that trusted fingerprint and select **Verify and add Node**. Main probes the model with the Node credential before saving the connection. The saved Node reconnects when Main restarts.

### Turn a Model Server into a Bot Node

Use a [guest installation on stock Ubuntu](MODEL-SERVER.md#use-a-provider-image-without-an-iso) and import the model you want. Select **Bot Node** and choose the **Cluster engineer** or **Release verifier** preset. The provisioning identity must be authorized in the guest to run the installed Bot Node setup. The separate transport identity forwards the Node model at `127.0.0.1:8788`, the bot gateway at `127.0.0.1:42618` and the Node's loopback status listener at `127.0.0.1:18792`. Keep OpenSSH `GatewayPorts no`. Set Main's separate `status_key_file` for the bot to read cluster health.

Main checks the active model, installs the pinned ZeroClaw build and creates a workspace with the selected role, skills and authorized MCP tools. Once the Node is ready, select **Talk to bot** in Main. Ask the bot to list the ready models to verify both the chat and the return path to Main. Node inference, status and the bot gateway use local interfaces on the Node. [Release scope and cloud acceptance](https://github.com/ZoriyAI/Robot-System/issues/124)

A managed reinstall carries the active role and skill files byte for byte and verifies that the existing Main pairing can still authenticate. It retains the previous Bot Node profile for recovery. After the upgrade, open the same Node in Main and ask for the ready model IDs again.

### Pause a Node for maintenance

In Main, choose **Pause for maintenance** on the Node's card. If it is the last ready copy of its model, confirm that you can pause access to that model. A response or Bot Node chat that has already started can finish. Wait until the card reads **Paused** before restarting or servicing the worker. Main continues routing to ready replicas and serving other models.

The pause remains active after a Main restart or an SSH reconnect. Choose **Resume service** after maintenance. Main adds the Node back to routing when its health check passes. The panel and the read-only Main MCP status distinguish an online worker from a worker accepting new requests. The pause covers traffic through this Main.

### Queue a background inference job

Set `"background_jobs_file": "jobs.sqlite3"` inside `node_panel` in the Main configuration. The path is relative to that file. Protect the database and its accompanying files as you would private chat history. Main stores the prompt and answer locally and requires the operator credential.

In Main, open **Background jobs**, choose a Node and its model, write a prompt and set the output limit. Select **Queue request**, then reopen **Job history** for the numbered receipt. Use **Older jobs** to find earlier receipts. While the task waits you can cancel it. A pending task can wait for the chosen Node through an outage or a Main restart. An active task releases its Node slot when it finishes.

Main applies its configured thinking preference to background inference. The worker request uses the same 420-second timeout as interactive inference. The queue limit covers waiting and running jobs. Past receipts remain in the local database after a slot becomes available.

The task stays on the selected Node and model. If the connection breaks after Main dispatches it, the receipt shows **Outcome unknown**. Review it before submitting another attempt. Identical API submissions using one request UUID return the same job. Main rejects a changed request under that UUID. [Live cloud test](CLUSTER-BACKGROUND-JOBS-RESULTS.json)

### Keep a task on your own machines

On each Node card, choose **Node location** and mark it **Local**, **Cloud**, or **Unspecified**. Use your own knowledge of the machine and its network. Main saves this decision across restarts.

When creating a background job, choose **Local Nodes only** for work that needs to stay on your own machines. Main shows your configured local Nodes and checks the location before dispatch. If you unset the location of a waiting job's Node, Main holds the job until the operator marks that same Node local again. Standard background jobs run on the expressly selected Node. The inference key and read-only status key cannot change Node locations. [Home and cloud verification](CLUSTER-LOCAL-PLACEMENT-RESULTS.json)

### Diagnose a Node and share a redacted report

Check the reason on the Node card. Main distinguishes an unreachable connection, a refused worker key, an unavailable model, an expired check and maintenance. The probe figure measures one model-catalog request, including round-trip delay. It helps diagnose the connection. Inference speed uses separate benchmarks.

Choose **Download diagnostic report** to save JSON locally. In the file, Main uses aliases such as `node-1` and `model-1`. The report includes measured check timings, observed context limits, the connection type and state. Keys, addresses, filenames, deployment digests and prompts stay out of the file. Main's read-only MCP also exposes the observed routing reason. [Live outage and recovery check](CLUSTER-DIAGNOSTICS-RESULTS.json) · [Compare workflows](CLUSTER-NODE-MODES.en.md)

## Repeat this preview

The planner fixture uses exact model identities and simulated node resource reports. The storage test uses deterministic synthetic files. Results did not exercise a deployed central Server, network routing, or a mounted Workstation disk.

```bash
python3 -B -m model_server.cluster_plan docs/CLUSTER-PLACEMENT-EXAMPLE.json --as-of 2026-12-12T02:44:00+00:00
python3 -B docs/experiments/cluster-storage-checks.py cluster-check cluster-check.json
python3 -B -m model_server.cluster_center reserve cluster.sqlite3 docs/CLUSTER-PLACEMENT-EXAMPLE.json sample-allocation --as-of 2026-12-12T02:44:00+00:00
python3 -B -m model_server.cluster_center snapshot cluster.sqlite3 cluster-snapshot.sqlite3
```

The next live acceptance uses two nodes in disposable QEMU guests. It checks enrollment, interrupted transfer, independently verified readiness, a single OpenCode connection, routing to either matching replica, and rejection after stale heartbeat. Workstation acceptance repeats attachment and cold reopen with a separate virtual datastore disk and verifies a node move, Server restore and Node promotion.
