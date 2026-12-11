# Architecture

[Русский](ARCHITECTURE.md) · [English documentation](README.md)

[Documentation](README.md) · [First Run](QUICKSTART.en.md) · [Roadmap](ROADMAP.en.md)

Robot-System unites three experiments. Each has its own inputs, persistence, and verification criteria.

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
        Train --> Result["VirtIO serial · result receipt"]
    end
~~~

## Robot X

UEFI loads BOOTX64.EFI. The kernel sets up its own page tables, GDT/TSS, interrupt handlers, and a local APIC timer. The console runs in ring 3 and accesses UART and the block disk via system calls. The build script launches the real kernel in OVMF/QEMU/KVM.

The VirtIO journal confirms persistence after a cache flush. On the second cold boot, marks, notes, and session text are restored. The checklist version is stored in a separate entry. [Implementation](../kernel) · [User Console](../user)

New disks `RBTLOG02` hold 1024 events. The zero sector contains a format marker. Following it, each event has two 512-byte sectors with identical sequence numbers and checksums. The guest writes and flushes the cache for each copy in turn. Upon boot, a single valid copy is sufficient. If the first copy of the last event is damaged, the second is empty, and there are no further entries, the guest loads the verified prefix and permits the next write. If a gap occurs in the middle, copies conflict, or a read error happens, the guest blocks the write and leaves the disk unchanged.

Disks `RBTLOG01` with 128 or 1024 sectors are read using the legacy rules. Command `boot_kernel.py --grow-state` copies a valid journal to a new disk with the same sequence numbers. A damaged source requires manual inspection.

To continue a full session, stop the VM and run `python3 -B boot_kernel.py --compact-state .runs/ПРОГОН/state.img`. The command creates a new disk with open tasks, the last checkpoint, a checklist version, and the 64 most recent notes. The number of notes is a parameter `--keep-notes`. In `compaction.json` are listed hashes, the original session, and the mapping of open task numbers. Completed tasks and old notes remain on the source disk. Open the fresh disk with command `boot_kernel.py --interactive --state-disk` using the path from the output.

| State of the two sectors | RBTLOG02 replay |
| --- | --- |
| One copy is valid and the other is empty or has an invalid checksum | Recover the record from the valid copy. |
| An interrupted primary write, an empty mirror, and no later records | Open the verified prefix and allow the next append. |
| A gap between records, two corrupt nonempty copies, or conflicting valid copies | Block writes and keep the disk available for inspection. |

Unit tests cover every byte boundary for an interrupted write to either or both copies. CI boots intact and damaged disks in QEMU/TCG and checks migration and repeat completion after a compacted disk cold boots. Detecting complete erasure of both final sectors requires an independent copy or a previously saved disk hash.

## Device Simulation

The registry outputs a list of capabilities and generation for each virtual device. The model receives this list. The server checks arguments, generation, and access rights before addressing the adapter. The profile and OpenAPI schema change upon connecting and disconnecting virtual devices. [Protocol and Verification](ROBOT-SIMULATION.en.md)

Studio's integrated workflow calls a virtual camera skill over MCP, verifies the HTTP readback, and records it through the Robot X console. The two guests run in sequence. A single ID connects the SQLite task, camera result, and cold-boot checkpoint. [Recording and receipt](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)

## VM for CPU Training

The installer prepares a VMDK, NoCloud, and, if necessary, a VMX. Data, weights, and Python packages are delivered to the guest via a read-only ISO. The trainer saves the adapter to the guest disk. The observed result contains hashes, time, RSS, and evaluation results before and after adapter reload.

~~~text
kernel/            UEFI, x86-64, memory management, VirtIO
user/              ring 3 console
boot_kernel.py     Robot X build and cold-boot test
install.py         profile setup and CPU training verification
robot_api.py       guest HTTP API
robot_runtime.py   virtual devices and capability registry
training/          dataset, training scripts and payload builder
presentation/      standalone interactive presentation
~~~
