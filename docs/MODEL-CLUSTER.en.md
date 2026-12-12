# Model Server cluster

[Русский](MODEL-CLUSTER.md) · [Interactive preview](https://zoriyai.github.io/Robot-System/#model-cluster) · [Placement and storage evidence](CLUSTER-PREVIEW-RESULTS.json)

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

## Repeat this preview

The planner fixture uses exact model identities and simulated node resource reports. The storage test uses deterministic synthetic files. Results did not exercise a deployed central Server, network routing, or a mounted Workstation disk.

```bash
python3 -B -m model_server.cluster_plan docs/CLUSTER-PLACEMENT-EXAMPLE.json --as-of 2026-12-12T02:44:00+00:00
python3 -B docs/experiments/cluster-storage-checks.py cluster-check cluster-check.json
python3 -B -m model_server.cluster_center reserve cluster.sqlite3 docs/CLUSTER-PLACEMENT-EXAMPLE.json sample-allocation --as-of 2026-12-12T02:44:00+00:00
python3 -B -m model_server.cluster_center snapshot cluster.sqlite3 cluster-snapshot.sqlite3
```

The next live acceptance uses two nodes in disposable QEMU guests. It checks enrollment, interrupted transfer, independently verified readiness, a single OpenCode connection, routing to either matching replica, and rejection after stale heartbeat. Workstation acceptance repeats attachment and cold reopen with a separate virtual datastore disk and verifies a node move, Server restore and Node promotion.
