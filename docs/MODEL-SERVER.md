# Run Model Server

[На русском](MODEL-SERVER.ru.md) · [Documentation](README.md) · [Measured performance and candidate models](MODEL-SERVER-DESIGN.md)

The **Model Server** profile uses Ubuntu 24.04 x86‑64 and the bundled installation recipe for the CPU build of llama.cpp. Start with **32 GiB of VM RAM**. Use 64 GiB when you want more room for larger weights and context. GGUF files stay on the virtual disk between runs. One model serves requests at a time. OpenCode runs its project tools on your computer.

[![Verified Model Server dashboard with two uploaded models and one active inference service](assets/model-server-dashboard.png)](assets/model-server-dashboard.png)

## Try it on your computer

1. Open Viewfinder Studio **from this source checkout** using `./start-studio.sh`.
2. In **Installation → Model Server**, select a new VM and set the RAM, vCPU count, and virtual disk capacity. A first run can use 32 GiB, 4 vCPUs and a 96 GiB sparse disk. The computer needs the VM RAM plus an 8 GiB reserve. Leave room on the physical disk for the files you will actually store.
3. Use **Get and verify Ubuntu** under the training VM settings or supply an Ubuntu 24.04 minimal amd64 cloud image with the matching `SHA256SUMS` alongside it.
4. Select **Start Model Server**. The installer creates a new disk in `.runs/`, installs llama.cpp and its required libraries inside Ubuntu, and checks the guest SSH host key through the VM's boot channel.
5. Select **Open model library** in the resulting job. This opens the dashboard through the local SSH tunnel. Keep the Studio job running during use. Resume the same saved VM to reuse its library.

The terminal entry point starts the same service. QEMU/KVM, `qemu-img`, `xorriso`, and the OpenSSH client tools are required for the local VM.

```bash
python3 -B install.py model-server --ram-gib 32 --vcpus 4 --disk-gib 96 --run --open
```

To use a different verified Ubuntu image, add `--ubuntu-image /path/to/noble-minimal-cloudimg-amd64.img`. Use `--resume .runs/model-server-YYYYMMDDTHHMMSSffffffZ --open` to reopen the previously printed run path.

## Set up a rented Ubuntu VM

1. Choose Ubuntu 24.04 x86‑64, at least 32 GiB of memory and enough SSD space for your model library. Enable key-based SSH through your provider.
2. In the **VM**, obtain this source checkout and run the guest installer. The same command can use `--engine-archive` with a local copy of the exact [pinned llama.cpp CPU archive](https://github.com/ggml-org/llama.cpp/releases/tag/b13171). Guest setup verifies its SHA‑256 before unpacking.

```bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
sudo python3 -B install.py model-server --guest-install
```

3. In the provider console, run `sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` to get the authoritative host fingerprint. Match it when adding the VM's host key to your SSH known hosts. Use the provider console or a verified SSH session to read the dashboard key with `sudo cat /var/lib/robot-model-server/admin.key`.
4. On your computer, open the SSH tunnel to the guest, then visit `http://127.0.0.1:18788` and enter the dashboard key. Keep the SSH process running. The dashboard and inference service listen on guest loopback. [OpenSSH forwarding options](https://man.openbsd.org/ssh#L)

```bash
ssh -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes -NT \
  -L 127.0.0.1:18788:127.0.0.1:8788 ubuntu@YOUR_VM
```

## Store and activate a GGUF

- In **GGUF catalog**, use **Download**. The guest fetches the exact revision, checks the size and SHA‑256 of each file, and lists the model after processing every shard. **Qwen3 0.6B · connection check** is a small first download for verifying the setup.
- To add a single GGUF from your computer, use **Upload a GGUF file**, provide a stable model ID such as `my-model`, and optionally enter the publisher's SHA‑256. The VM records the observed checksum. Use the pinned catalog to import catalog models with multiple shards.
- Choose context and CPU threads under **On this VM**. Select **Activate** next to the model. The dashboard shows the current operation and the active model. The controller drains the previous request, stops the engine unit, checks memory and waits for a visible streaming answer. Choose a smaller model or shorter context if admission fails.
- **Stop model** frees the engine's active working memory. To stop the VM itself, close the Studio job or shut down the rented VM through your provider. Restarting the VM preserves the library. Activate a stored model to resume inference.

## Connect OpenCode

1. In the dashboard, select OpenCode **1.x** or **2.x**, then **Prepare connection**.
2. Copy the `opencode.json` example. In a new project save it at the project root. In an existing project, merge the generated provider entry with your settings. The URL is your current loopback tunnel, and the selected ID is `robot-cpu/<model-id>`.
3. Copy the API key separately. On Linux or macOS, launch OpenCode from a shell with the key in the environment. Paste the key at the hidden prompt. OpenCode's file tools run in the local project. Any prompt or project content passed to the selected model travels to the VM. [OpenCode v1 configuration](https://opencode.ai/v1/docs/providers/#llamacpp) · [OpenCode v2 configuration](https://opencode.ai/docs/providers/#custom)

```bash
read -rsp "Model Server API key: " ROBOT_MODEL_API_KEY
printf '\n'
export ROBOT_MODEL_API_KEY
opencode -m robot-cpu/connection-check
```

Use your real active ID in the last command. If the tunnel moves to another local port, prepare the connection again. Send a short question to confirm the connection, then try the intended tool workflow.

## Verified local workflow

A 32 GiB, four-vCPU QEMU guest downloaded Qwen3 0.6B from the catalog and accepted a second GGUF upload. It switched active IDs, rejected a concurrent control action, and kept both models after a guest upgrade and a cold resume through Studio. OpenCode 1.19.0 completed an isolated read-and-edit task with the Qwen3 4B model. File readback and the final confirmation both matched. [Machine-readable evidence](MODEL-SERVER-RESULTS.json)

## Diagnose

| Symptom | Check |
| --- | --- |
| Waiting for Ubuntu | Open the Studio job journal and the `boot-*.log` in its artifact directory. Check image integrity, RAM, and guest internet access. |
| GGUF download or upload fails | Check VM disk space. Use a llama.cpp GGUF export and compare its checksum with the exact revision. |
| Model cannot start | Look at `sudo journalctl -u robot-model-engine.service -n 60` in the guest. Check RAM, context and GGUF compatibility. The service has a cgroup memory ceiling and a single inference slot. |
| OpenCode cannot find the model | Check the SSH tunnel, copied API key, and active model ID. Get updated settings after switching models. |
| Long agent requests are slow | Compare with the [local benchmarks](MODEL-SERVER-DESIGN.md#64-gib-lab), then measure a representative OpenCode task on the planned CPU. |

The integrated local path uses QEMU/KVM. The Ubuntu VM install command is also available for rented guests that expose systemd and cgroup v2. Provider-specific availability and speed depend on the selected VM.
