# Architecture

[Русский](ARCHITECTURE.md) · [English documentation](README.md)

[First run](QUICKSTART.en.md) · [Roadmap](ROADMAP.en.md)

Studio starts four independent profiles. Robot X boots a custom kernel. Simulation, fine-tuning, and the Model Server use separate Ubuntu VMs with their own disks and checks.

~~~mermaid
flowchart LR
    subgraph RX["Robot X · custom kernel"]
        EFI["UEFI"] --> Kernel["x86-64 kernel"]
        Kernel --> Console["Ring 3 · console"]
        Kernel --> State["VirtIO · state disk"]
        Console --> UART["UART · I/O"]
    end
    subgraph SV["Separate Ubuntu VM · simulation"]
        Assistant["Local Huihui"] --> Bridge["Host-side workflow"]
        Bridge --> API["Guest HTTP API"]
        API --> Sim["Virtual camera and drive"]
    end
    Bridge -->|Studio carries the task ID and result| Console
    subgraph TV["Separate Ubuntu VM · training"]
        Payload["Offline ISO · model and packages"] --> Train["PyTorch / PEFT · CPU"]
        Train --> Adapter["LoRA adapter"]
        Train --> Result["VirtIO serial · results"]
    end
    subgraph MS["Ubuntu VM · Model Server"]
        Library["GGUF library"] --> Engine["llama.cpp · CPU"]
        Client["OpenCode on your computer"] -->|SSH tunnel| Engine
    end
~~~

## What runs where

Your Linux host runs Studio and QEMU. Studio starts a workflow, displays logs, and stores its artifacts in the local installation's `.runs` folder. A Robot X VM boots the custom kernel and keeps its checklist on its state disk. Separate Ubuntu VMs run the training program, llama.cpp, or the simulator. A model can ask the simulator for a permitted action, with arguments validated by the runtime. The model and the exposed tools are userspace programs. [Choose a workflow](USER-GUIDE.en.md) · [Agent operation policy](ROBOT-AGENTS.en.md#model-operation-policy)

## Robot X

UEFI loads `BOOTX64.EFI`. The kernel sets up page tables, GDT/TSS, interrupt handlers, and the local APIC timer. The ring 3 console accesses UART and the block disk through system calls. The boot test runs the compiled kernel in QEMU with OVMF firmware.

Robot X acknowledges a write after flushing the VirtIO disk cache. It recovers checklist marks, notes, and the session description on the next boot from the same disk. The journal records the checklist version separately. [Kernel](../kernel) · [Console](../user)

New disks `RBTLOG02` hold 1024 events. The zero sector contains a format marker. Following it, each event has two 512-byte sectors with identical sequence numbers and checksums. The guest writes and flushes the cache for each copy in turn. Upon boot, a single valid copy is sufficient. If the first copy of the last event is damaged, the second is empty, and there are no further entries, the guest loads the verified prefix and permits the next write. If a gap occurs in the middle, copies conflict, or a read error happens, the guest blocks the write and leaves the disk unchanged.

Disks `RBTLOG01` with 128 or 1024 sectors are read using the legacy rules. Command `boot_kernel.py --grow-state` copies a valid journal to a new disk with the same sequence numbers. A damaged source requires manual inspection.

To continue a full session, stop the VM and run `python3 -B boot_kernel.py --compact-state .runs/ПРОГОН/state.img`. The command creates a new disk with open tasks, the last checkpoint, a checklist version, and the 64 most recent notes. The number of notes is a parameter `--keep-notes`. In `compaction.json` are listed hashes, the original session, and the mapping of open task numbers. Completed tasks and old notes remain on the source disk. Open the fresh disk with command `boot_kernel.py --interactive --state-disk` using the path from the output.

| State of the two sectors | RBTLOG02 replay |
| --- | --- |
| One copy is valid and the other is empty or has an invalid checksum | Recover the record from the valid copy. |
| An interrupted primary write, an empty mirror, and no later records | Open the verified prefix and allow the next append. |
| A gap between records, two corrupt nonempty copies, or conflicting valid copies | Block writes and keep the disk available for inspection. |

Unit tests cover every byte boundary for an interrupted write to either or both copies. CI boots intact and damaged disks in QEMU/TCG and checks migration and repeat completion after a compacted disk cold boots. Detecting complete erasure of both final sectors requires an independent copy or a previously saved disk hash.

### Console exception recovery

Robot X has one immutable ring‑3 console. On its first invalid-opcode exception, the kernel clears the console stack and restores the same checked user entry, selectors and flags used at startup. The console opens the existing journal. A second invalid-opcode exception in the same boot stops the console and emits a diagnostic. Other exceptions retain the kernel's stop policy. Resetting the console preserves committed disk records and discards its in-memory input.

The disposable QEMU test builds a separate user console with a deliberate architectural exception. It confirms that the first exception returns to a working prompt, the note and checklist completion survive, and the second exception reaches the stop marker. The shipped console does not include the test command. [Intel interrupt and exception reference](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html) · [KVM and TCG checks](ROBOT-X-CONSOLE-RECOVERY-RESULTS.json)

~~~bash
python3 -B verify_robot_x_recovery.py --accel tcg
~~~

### QEMU SATA journal experiment

The standard Robot X installer uses VirtIO. The SATA verification command builds a separate Robot X image and connects one disposable journal disk to the emulated ICH9 controller in QEMU q35. The image checks for a virtual environment. Its ATA identify request must find the explicit state-disk serial, the expected 512-byte sector layout and the current journal header before opening the writable journal. It checks command completion and flushes within a guest timer deadline.

Both KVM and TCG runs wrote and reopened the same SATA journal. The checklist, confirmed note and session returned. At each accelerator the test rejected a wrong serial and a correct serial with a different disk format. The rejected images remained byte-for-byte identical. The test covers QEMU's controller. Physical SATA, firmware handoff, USB storage and native VMware still require separate verification. [Run results](ROBOT-X-SATA-RESULTS.json) · [Intel AHCI 1.3.1](https://www.intel.com/content/www/us/en/io/serial-ata/ahci.html) · [QEMU disk options](https://www.qemu.org/docs/master/system/qemu-manpage.html)

~~~bash
python3 -B verify_robot_x_sata.py --accel tcg
~~~

### Console error policy and journal recovery

| Conditions | Observed contract |
| --- | --- |
| A console text buffer lies outside the permitted memory or exceeds its write bound | The syscall returns `UINT64_MAX`. Output comes from a supervisor alias to the validated user pages. |
| A block buffer crosses the stack boundary, or a sector lies beyond the journal device | The syscall returns `UINT64_MAX`. Read buffers are checked before the backend is accessed. The same address check covers a mirrored two-sector read. |
| An unsupported syscall number arrives from the console | It returns `UINT64_MAX` to the guest console. |
| The ring‑3 console raises its first invalid-opcode exception | The kernel resets its stack and returns to the validated console entry. Committed journal records remain available. |
| The invalid-opcode exception repeats, or another fault reaches the stop path | The kernel records a serial diagnostic and halts the guest. Physical stop acceptance requires a separate board and controller check. |

Both virtual disk backends ran nine boots in KVM and nine in TCG. The 36 boots covered a torn tail followed by a confirmed append, a corrupt middle left intact, a copied migration, a compacted checklist reopened from disk, and a stalled write that received no success acknowledgment. VirtIO read the old format directly. The SATA build required a migrated copy and left the original legacy disk byte-for-byte intact. [Four combinations and firmware hashes](ROBOT-X-JOURNAL-BACKENDS-RESULTS.json)

~~~bash
for accelerator in kvm tcg; do
  python3 -B tests/journal_smoke.py --transport virtio --accel "$accelerator"
  python3 -B tests/journal_smoke.py --transport ahci --accel "$accelerator"
done
~~~

## Device Simulation

The registry outputs a list of capabilities and generation for each virtual device. The model receives this list. The server checks arguments, generation, and access rights before addressing the adapter. The profile and OpenAPI schema change upon connecting and disconnecting virtual devices. [Protocol and Verification](ROBOT-SIMULATION.en.md)

Studio's integrated workflow calls a virtual camera skill over MCP, verifies the HTTP readback, and records it through the Robot X console. The two guests run in sequence. A single ID connects the SQLite task, camera result, and cold-boot checkpoint. [Recording and receipt](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)

## VM for CPU Training

The installer prepares a VMDK disk, NoCloud settings, and a VMX profile when needed. A read-only ISO delivers the dataset, weights, and Python packages. The trainer writes the adapter to the Ubuntu disk. The report records hashes, elapsed time, peak RSS, and evaluation scores before training and after reloading the adapter.

## Model Server

The Ubuntu VM stores GGUF files on its disk. The dashboard checks space and estimates memory for the selected context before transfer. For public Hugging Face links, the server pins the revision and verifies each part before adding it to the library. A cgroup-limited llama.cpp service runs one model at a time. OpenCode connects through SSH and runs its project tools on your computer. [Installation and OpenCode](MODEL-SERVER.md)

~~~text
kernel/            UEFI, x86-64, memory management, VirtIO
user/              ring 3 console
boot_kernel.py     Robot X build and cold-boot test
install.py         profile setup and CPU training verification
robot_api.py       guest HTTP API
robot_runtime.py   virtual devices and capability registry
training/          dataset, training scripts and payload builder
model_server/      GGUF library, dashboard, and llama.cpp control
presentation/      standalone interactive presentation
~~~
