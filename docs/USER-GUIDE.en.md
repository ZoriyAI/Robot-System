# Robot-System user guide

[Русская версия](USER-GUIDE.md) · [Documentation index](README.md) · [Interactive showcase](https://zoriyai.github.io/Robot-System/#use-cases)

Robot-System gives you four ways to work with local AI and virtual robots. Start with the result you want. Each workflow can be tried on its own, and each has an example with a result you can verify.

| I want to… | Choose | First result |
| --- | --- | --- |
| Have a model for OpenCode when my computer lacks video memory | **Model Server** | A model in an Ubuntu VM streams a reply to your client. |
| Teach a local model to answer a particular kind of request | **Training VM** | A saved LoRA adapter is evaluated on independent examples. |
| Test software actions before connecting a camera or drive | **Simulator** | A virtual device changes state and its task result appears in the queue. |
| Boot a small system and see what it remembers after power-off | **Robot X** | A completed checklist item, note, and session description return from disk. |

## Get Viewfinder Studio running

Studio is the installer and workspace that opens in your browser. For the local route, start on **Linux x86‑64**. Use Python 3.12 or newer and the Linux packages listed in the Studio guide. QEMU creates the virtual computer. KVM is Linux's hardware acceleration for QEMU. The CPU model, training, and simulator workflows use KVM for their verified local route. Robot X also has a software-emulation route through QEMU/TCG. [Packages and first launch](STUDIO.en.md#first-launch)

1. Open the release list, choose the current prerelease, and download `Viewfinder-Studio-linux-x86_64.zip` and `SHA256SUMS` from that same page. Place them in one folder. On Linux, the command below prints `Viewfinder-Studio-linux-x86_64.zip: OK` when the downloaded archive matches.

   ~~~bash
   sha256sum --check --ignore-missing SHA256SUMS
   ~~~

2. Extract the ZIP into a folder you can write to. Open a terminal in `Viewfinder-Studio` and run `./start-studio.sh`. If the browser does not open, copy the local address from the terminal. The page opens in English on a first run. Select **RU** to switch languages.
3. Open **Tools and measurements → Host prerequisites** for a readiness check. You can reproduce it with `python3 -B studio.py --doctor`. If an operation is blocked, read the requirement next to its button. A build tool, signed Ubuntu image, and KVM support are different requirements.
4. Choose the first workflow below. Studio runs one launch job at a time. Keep it open while a guest is running. Its disks and logs are in the installation's `.runs` folder. [Official release downloads](https://github.com/ZoriyAI/Robot-System/releases)

## Model Server

Use this when you already have a language model or want to try a model from the catalog. Your editor and project files stay on your computer. OpenCode sends requests through an SSH tunnel to llama.cpp in the Ubuntu VM. The server stores GGUF files on disk and runs one model at a time on the CPU. GGUF is the model file format, and RAM is the memory used while a model is running. [Full Model Server guide](MODEL-SERVER.md)

1. In **Setup → CPU fine-tuning**, select **Download and verify Ubuntu** with QEMU selected. This supplies an Ubuntu image to **Model Server**. For a manual download, keep `.img`, `SHA256SUMS`, and `SHA256SUMS.gpg` from the same Ubuntu release together. Studio verifies the publisher signature and file digest.
2. In **Setup → Model Server**, choose **New virtual machine**. A first model can use **32 GiB**, **4 vCPUs**, and a **96 GiB** virtual disk. That disk grows as you add files. Your Linux machine also needs free memory for the VM and the displayed host reserve. Select **Start Model Server**. Wait for **Open model library**.
3. In the library, choose **Add model → Catalog** and start with the small **Qwen3 0.6B** connection-check model. The same menu accepts a public Hugging Face link or a GGUF file. A split GGUF is a model stored as several files. The panel imports its parts from the same model revision and tells you whether the weights fit on disk and are estimated to fit in RAM.
   If a Hugging Face download was interrupted, choose the same model again and use **Continue download**. [How the VM keeps the partial download](MODEL-SERVER.md#continue-a-download)
4. When the model appears in the library, select **Activate**. Wait for the model name in the active panel. Keeping a model in the library uses disk space. Activating it brings the weights and working data into RAM. Use **Stop model** to free the engine's working memory before choosing another heavy workload.
5. In the dashboard, select your OpenCode version, then **Prepare connection**. Add the generated provider to `opencode.json` at your project root and copy the key to the environment as the instructions show. Keep the SSH tunnel open. Use the displayed `robot-cpu/<model-id>` in OpenCode. Ask for one short reply to check the connection. [OpenCode configuration and test command](MODEL-SERVER.md#connect-opencode)
6. To see how the request ran, open **Recent client requests** in the dashboard. The list updates when OpenCode finishes. You can download the timings without the content of your conversation. [Read the measurements](MODEL-SERVER.md#inspect-client-requests)

[Compare settings measured on this VM](MODEL-SERVER.md#use-settings-measured-on-this-vm)

Use **Next step** to jump to the relevant section at each stage. If a request exceeds the context window, **Recent client requests** shows both counts. Start a new session, share fewer files, or check RAM before raising the context.

**What success looks like.** The dashboard shows the active ID and your OpenCode session receives text. If the VM is closed, choose the same saved VM on the next launch to reuse the library. A connection error usually means checking the active ID, tunnel address, then the key. If memory is insufficient, use a smaller model or lower the requested context and check the panel estimate again.

**For larger models or a rented VM.** The 32 GiB starting point is for the tested profile. A larger GGUF and a longer context use more memory. With rented Ubuntu, install the guest recipe inside that VM and connect from your own computer over SSH. The guides identify the verified local results and the open provider acceptance. Compare time to first response, generation speed, and correctness on the task you use. [Rented Ubuntu instructions](MODEL-SERVER.md#set-up-a-rented-ubuntu-vm) · [Model measurements and conditions](MODEL-SERVER-DESIGN.md)

Once a model is running, the memory disclosure shows the launch estimate and the Linux counters. Use both those readings and the guest's available memory when choosing your next model or context. [How to read memory](MODEL-SERVER.md#read-live-memory)

The **Speed and accuracy** panel keeps built-in test results on the guest and can export them. Reuse the same task and verify the scored answer after each settings change. [Compare settings](MODEL-SERVER.md#save-and-compare-measurements)

## Training VM

Use this when you have examples of what you want a model to answer. The VM trains a LoRA adapter on the CPU. An adapter contains learned changes and loads alongside the original model. The bundled benchmark teaches four categories of robot commands. The JSONL route lets you supply your own instructions and expected answers. [CPU fine-tuning and example data](CPU-TRAINING.en.md)

1. Choose the bundled intent test or the published `route-train.jsonl` and `route-heldout.jsonl` example. JSONL means one JSON object per line. Keep the model's practice examples and the examples used to measure it in separate files. For the published JSONL example, use the pinned Qwen2.5‑0.5B‑Instruct revision from the guide.
2. Download the model snapshot and install the pinned CPU packages into a folder as shown in the training guide. Run `training/prepare_lora.py` from the project directory. It prints the path to `lora-cpu.iso`. The ISO includes the prepared model, Python packages, and text data. These items can then be read from the VM without fetching them during training.
3. In **Setup → CPU fine-tuning**, choose **QEMU/KVM**, the verified Ubuntu image, **20 GiB RAM**, and **4 vCPUs** for the first example. Enter the path to the LoRA ISO and enable **Start training after setup**. To save work as it runs, enter `4` under **Training recovery**. Select **Prepare training VM**.
4. Watch **Latest run**. Progress in `training-result.log` includes lines such as `ROBOT_LORA_CHECKPOINT step=8`. If you cancel after a saved step, choose that run under **Continue CPU training**. Leave its `training.vmdk`, `seed.iso`, `cpu.iso`, and `profile.json` together. A resumed run opens the original disk. [CLI recovery and error cases](CPU-TRAINING.en.md#resume-interrupted-cpu-lora-training)

**What success looks like.** Open **Download run results** and check `adapter_reloaded`. Compare `heldout_before` and `heldout_after`. For the published JSONL example the original model gave 3 exact answers out of 12 and the saved adapter gave 10. Training input tokens per second counts examples being read for training. Model Server generation tokens per second counts new output. [JSONL results](SFT-RESULTS.json) · [How to read the measurements](BENCHMARKS.en.md)

**If a run stops.** A line-too-long message identifies the split and line. Shorten the example or choose a suitable sequence length in the packager and build the ISO again. If guest memory is too small, Studio preserves the report. Choose more guest RAM or a smaller compatible model. A training benchmark uses specific inputs and a fixed configuration, so use your own held-out examples before relying on an adapter.

For your own examples, **Setup → Build a LoRA package from your JSONL** prepares the offline ISO. Choose separate learning and verification JSONL files in the browser. Select the package from **CPU fine-tuning** when the build completes. [Build and reopen a package](CPU-TRAINING.en.md#build-the-training-iso-in-studio)

## Simulator and skills

Use this when you need to verify commands before operating a real device. The simulator gives software a virtual camera and drive, an HTTP API, and a task queue. A **skill** describes a named action. **MCP** is an interface an agent can use to discover and call tools. [Simulator and API reference](ROBOT-SIMULATION.en.md) · [Skills and MCP](ROBOT-AGENTS.en.md)

1. Download and verify Ubuntu in **Setup**. Open **Skills → Start simulator** and wait for **Simulator ready**.
2. Choose a bundled camera skill and a version, then **Run in simulator**. Open its entry in **Recent simulator tasks**. Search by the task ID if your automation later needs to find that result.
3. To demonstrate the longer workflow, stop the simulator and open **Tools and measurements → Simulator check**. Enable **Call a skill through MCP and recover the result in Robot X**, then **Run the check**. Start with the built-in action. The optional Huihui checkbox uses the already running local Huihui endpoint. The MCP check needs the SDK provided by the repository requirements. [Commands and recorded workflow](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)

**What success looks like.** The camera returns 640×480 for the set-mode skill. In the extended workflow, the result retains the same ID when read from Robot X after a cold boot. A stale device snapshot can be rejected. The original failure stays visible in the queue. For an eligible task, **Retry** creates one linked attempt. A virtual stop and the virtual work-zone limit can be checked separately. Physical-device validation needs its own hardware and adapter.

If this is your first launch, check KVM before restarting the simulator. The KVM and TCG test both passed, with medians of about 10 seconds and 1 minute 51 seconds to the guest's ready message on the measured host. [See what to do while Ubuntu loads](ROBOT-SIMULATION.en.md#when-the-simulator-is-still-starting)

## Robot X and saved work

Use this when you want to boot Robot X itself and test instructions, the console, and recovery. Robot X is the project's x86‑64 kernel and guest console. Its workspace is stored on a separate virtual disk. The simulator and model workflows use Ubuntu. [Architecture](ARCHITECTURE.en.md) · [Installable ISO guide](ISO.en.md)

1. Open **Workspace → Start a new session**, or obtain the ready Robot X ISO from Releases and use **Setup → Install Robot X from ISO → Install to virtual disks → Boot the installed VM**. For an ISO, choose a new VM folder so the original disk can be kept.
2. In **Startup checklist**, enter a task and choose **Add task**, then mark it complete. Add a note under **Notes**. Under **Session memory**, fill **What to resume** and choose **Save checkpoint**.
3. Choose **End session**. Under **Saved session**, pick the same run and choose **Reopen**. Keep `state.img` with the corresponding guest. Use a copy when growing or compacting an older journal or importing a new checklist. [Commands, saved disks, and TCG fallback](QUICKSTART.en.md#robot-x)

**What success looks like.** After reopening the same disk, Studio shows the completed item, the note, and the session text. From the CLI, `ROBOT_CONSOLE_READY` marks a successful boot. The automated report checks `startup_checklist`, `session`, and `memory`. [See the recorded Robot X run](DEMONSTRATIONS.en.md#robot-x--preserve-work-and-restore-it)

Robot X can recover its console once per boot after an invalid instruction. The restart restores committed records. If the console stops again, reopen that VM from its saved disk. [Console recovery and test replay](https://zoriyai.github.io/Robot-System/#robot-x-console-recovery)

The optional QEMU SATA lab checks whether the journal can reopen on an emulated ICH9 disk. The normal ISO continues to use VirtIO. [SATA verification](ARCHITECTURE.en.md#qemu-sata-journal-experiment)

## How to report an issue you can reproduce

Record which release, workflow, Linux or guest version, RAM and vCPU settings, and last visible status you saw. Open **Run log** or **Download run results** if available. Attach only the relevant output and leave access keys and private files out of a public report. The logs go in that run's `.runs` subfolder. Reusing the same disk and inputs makes it easier to check a retry. [Collect a report](RELEASING.en.md#external-verification) · [GitHub Issues](https://github.com/ZoriyAI/Robot-System/issues)
