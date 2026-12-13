# Roadmap

[Русский](ROADMAP.md) · [English documentation](README.md)

[CPU measurements](CPU-TRAINING.en.md) · [Release process](RELEASING.en.md) · [Propose a task](https://github.com/ZoriyAI/Robot-System/issues/new/choose)

MCP Node in Studio passed local verification. Team-mode acceptance next requires a single winner when two agents claim the same task, task results and notes after restart, and reviewed changes in isolated branches. [MCP verification](CLUSTER-MCP-NODE-RESULTS.json) · [Team workflow](TEAM-WORKFLOW.en.md)

Service Node gives local agents a task queue and project memory with private volumes. Next is supervised work from approved role profiles, including empty queue checks that leave the model idle. [Issue #145](https://github.com/ZoriyAI/Robot-System/issues/145) · [Service Node](SERVICE-NODE.en.md)

## Main panel and Bot Node

Main can attach a remote worker by IP, verify its host key and restore the outgoing connection. The first Bot Node preset installs ZeroClaw with a selected role and read-only MCP. The live rented Ubuntu test covers the panel, bot chat and reconnection. [Main panel](MODEL-CLUSTER.en.md#add-a-node-from-the-main-panel) · [Implementation issue](https://github.com/ZoriyAI/Robot-System/issues/123) · [Bot Node](https://github.com/ZoriyAI/Robot-System/issues/124)

Main can pause a Node for maintenance while it finishes active work. We verified an existing Vultr stream, a new home model response and the saved pause after restarting Main. [Maintenance guide](MODEL-CLUSTER.en.md#pause-a-node-for-maintenance) · [Results](CLUSTER-NODE-MAINTENANCE-RESULTS.json)

Main stores queued inference and job receipts locally. In the live test, a queued request survived a client close and Main restart. [Background jobs](MODEL-CLUSTER.en.md#queue-a-background-inference-job)

Main shows probe reasons and can export redacted diagnostics. [Compare cluster workflows](CLUSTER-NODE-MODES.en.md).

| Feature | Verified so far | Next check |
| --- | --- | --- |
| UEFI, own kernel, ring 3, UART and VirtIO | Verified in x86‑64 QEMU/KVM | Cold boot and state restore write on a specific board |
| Studio Readiness | Pre-launch requirement checks and cancellation of all launch types | Confirm first launch by external users on different distros |
| Change Checks | Build, source verification, real dual-guest load with TCG, and browser regressions in GitHub Actions | Study boot logs, restore, and snapshot tests for every change |
| Viewfinder Studio and ISO | Graphic prep, ISO install on virtual disks, and launch in Linux/QEMU | Verify first external launch and host compatibility |
| Checklist, notes, and session text | RBTLOG02 recovery, compaction to a new disk, RBTLOG01 support, and recovery of an MCP task after boot | Repeat with a model from the Model Server |
| CPU LoRA Qwen2.5 | 0.5B on 20/30/50 GiB, 1.5B on 50 GiB | Re-runs and independent task sets |
| CPU Model Server | GGUF library, public Hub and local imports, one active model, OpenCode over SSH | Repeat installation and connection on a rented Ubuntu VM, then verify an MCP skill call. [External verification checklist](MODEL-SERVER.md#verify-on-a-rented-vm) |
| VMDK and VMware-profile | Standard Ubuntu boots via AHCI in QEMU | Launch the same VMX in VMware Workstation |
| Virtual Camera and Actuator | API and live local Huihui verified in Ubuntu | Physical device adapter and safe stop verification |
| Tasks from external systems | SQLite queue, cancellation, cooperative deadlines, and result retrieval after restart | Repeat long-running operations and recovery in an independent environment |
| Agent Skills and MCP | JSON-skill versions, stdio MCP, and live call of a simulated device | Verify real device profiles separately. Studio already validates, publishes and runs skill versions in the simulator. |
| Space and media | Virtual position, straight-line planning, 0–8 m workspace, and latched stop | Maps, obstacles, video, STT, and TTS via device profiles |

## Verification on separate test systems

**Physical Robot X.** Requires a suitable x86‑64 UEFI board with accessible UART, a separate test medium, and a compatible state drive. The current kernel driver seeks a legacy VirtIO PCI block. A typical SATA or NVMe drive requires its own driver. For acceptance, record the board model, firmware, controller, UART log, state disk hashes, and re-read the note after a full power-off.

**VMware Workstation.** Needs a test system with Workstation installed. Open the generated `training.vmx` with a standard Ubuntu VMDK, SATA, and `seed.iso`. Verify cold start and NoCloud read. If a CPU LoRA ISO is applied, save the guest result and exact parameters separately. The AHCI test in QEMU confirms the virtual disk layout.

**Application Scenarios.** Direct control of a physical actuator allows a separate stop-check scenario, timeout, and legacy device version proof on the stand. Navigation experiments begin on a virtual actuator.
