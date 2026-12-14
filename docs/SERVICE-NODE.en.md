# Service Node for team tasks and memory

[Русский](SERVICE-NODE.md) · [Cluster documentation](README.md) · [Team workflow](TEAM-WORKFLOW.en.md)

Use a Service Node when several agents need to see the same queue and you want project notes available after a restart. Viewfinder Studio can start the services, check the queue and memory, create a team task and give each agent its own credential.

## Start on Ubuntu

1. Use an Ubuntu 24.04 x86-64 machine or an Ubuntu VM. The local test uses 2 vCPUs and 4 GiB of RAM. Install Docker Engine and the Docker Compose v2 plugin. Confirm that the account starting Studio can use the local Docker socket. [Docker installation on Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
2. Open Viewfinder Studio on that machine. Go to **Setup → Service Node for team tasks and memory → Start Service Node**. The first start creates the local credentials, pulls missing images by digest, verifies the pinned 66 MB embedding model and prepares the databases. Allow a few minutes for the first initialization.
3. Wait for **The task queue and project notes responded**. **Check services** reads the queue under a read-only role and calls a Basic Memory tool inside its own container. The test works even when the queue and memory are both empty.
4. Under **Give the team its first task**, enter a title and the outcome the agent should produce. **Add task to the queue** returns its ID. A retry with the same fields after an unconfirmed submission uses the same request ID within the open form.
5. Give **Worker 1** and **Worker 2** to different agents. Use **Read tasks** for a client that only needs to inspect the queue. Copy the Task MCP address and the selected key. Put the key in the client environment and send it as a Bearer authorization header to the local address.

The Studio profile stores its private files under `.runs/studio-service-node` in the unpacked directory. The queue and notes persist in separate Docker named volumes. **Stop services** keeps both volumes. After starting again, check the services and return to the task ID that Studio gave you.

In a fresh workspace with the OCI images cached, the first full Studio check took 142.8 seconds, including the embedding download. Two test workers tried to claim the Studio task and one received it. Both the queue note and memory note reopened on the same guest disk after a full reboot. [Run details](SERVICE-NODE-RESULTS.json)

If the work needs multiple agents, use a [Team Plan with file assignments and operator review](TEAM-PLAN.en.md).

To add a third or later executor, [register its own worker ID](TEAM-WORKERS.en.md). Studio checks that the queue has stopped before adding a role.

For one external review, [choose a task for outside reading and withdraw its access in Studio](CLOUD-REVIEW.en.md).

Use [Team Memory](TEAM-MEMORY.en.md) to publish approved handoffs and project decisions to authenticated roles. It stores its notes in a separate Basic Memory volume.

Open [shared Agent Node results](TEAM-ATTEMPTS.en.md) to see an attempt from another machine. The Service Node uses the same task queue to store the summary.

## Choose a private range for a new Service Node

Leave **Private network settings** blank to use Docker's automatic allocation. For a separate new Service Node, you can supply an unused private IPv4 /26 before starting. Ask the network administrator for the range when the VM shares an organization's infrastructure. Studio checks local routes and Docker networks before writing the new workspace settings. Preserve the state directory when you restart.

If Docker has used all its default address pools, open Studio with a separate Service Node state directory. Choose **Private network settings**, enter the network address of the allocated /26 and start the service. The repair is local to the new Compose project. Existing queues keep their original addresses and data.

~~~sh
./start-studio.sh --service-state /path/to/separate-service-workspace
python3 -B -m service_node --state /path/to/separate-service-workspace init --network-pool 10.42.200.0/26
~~~

The command uses an example range. In a real deployment use one that does not overlap a host route, VPN or Docker bridge. Compose gives the task queue, downloads, Basic Memory and Team Memory separate subnets. The task endpoint binds to loopback and Basic Memory keeps its internal network.

Use **Check services** after a first startup. A Basic Memory message means that the task queue already responded and Studio is waiting for readable project notes. In the live guest an overlapping second setup was refused, and the original task remained readable after Basic Memory started with its internal subnet. [Studio screen](assets/studio-service-network.en.png) · [Native verification](SERVICE-NODE-NETWORK-RESULTS.json) · [Docker network allocation](https://docs.docker.com/reference/cli/docker/network/create/#specify-advanced-options)

## Connect a local OpenCode client

Use the address shown in Studio in the OpenCode 2 project configuration. This example uses port 31301.

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "robot-system-tasks": {
        "type": "remote",
        "url": "http://127.0.0.1:31301/mcp",
        "oauth": false,
        "headers": { "Authorization": "Bearer {env:ROBOT_SYSTEM_TASK_KEY}" }
      }
    }
  }
}
```

Ask your agent to list its available tasks, then call `advance` with `op: claim` for the chosen task ID. Let the agent run the authorized work for that task only when it owns the claim. Use short leases and renew before expiry. Use the separate [MCP Node setup](CLUSTER-MCP.en.md#mcp-node) to provide shared role instructions and skill files.

The local task endpoint requires a key and listens on loopback. Basic Memory's port remains inside its container. The current setup verifies task access and local project memory. Automatic cloud-agent enrollment and cross-provider wakeups remain release gates for remote team operation.

To check the queue on a timer and see the resulting work in Studio, follow the [scheduled agent guide](AGENT-WORKER.en.md).

## Run it without Studio

From the unpacked Robot-System directory, choose a private directory and an available local port.

```sh
python3 -B -m service_node --state ./service-workspace init --task-port 31301
python3 -B -m service_node --state ./service-workspace start
python3 -B -m service_node --state ./service-workspace check
python3 -B -m service_node --state ./service-workspace stop
```

`init` keeps the existing identity and credentials on repeat with the same settings. The worker keys can read and claim tasks carrying the issued project tag. Task submission uses the local operator credential. Keep the operator key in the private workspace.

If startup reports a Docker error, confirm Docker Compose is available on the machine where Studio runs. A used port can prevent the queue from binding. If a first launch is still preparing its databases, wait for it to finish and try **Check services**. [Task Orchestrator upstream](https://github.com/jpicklyk/task-orchestrator) · [Basic Memory 1.1.0](https://github.com/basicmachines-co/basic-memory/releases/tag/v1.1.0) · [Product test record](SERVICE-NODE-RESULTS.json)
