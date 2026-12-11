# Quick start

[Русский](QUICKSTART.md) · [English documentation](README.md)

[Documentation](README.md) · [Architecture](ARCHITECTURE.en.md) · [CPU Measurements](CPU-TRAINING.en.md)

These commands assume you are in the unpacked Robot-System folder on Linux x86‑64. For a first run from the browser, follow the [user guide](USER-GUIDE.en.md). If you already downloaded the Robot X ISO, use the [VM installation guide](ISO.en.md).

| Task | CLI to start with | Where to verify |
| --- | --- | --- |
| Boot Robot X and recover a checklist | `python3 -B boot_kernel.py` | In `.runs/kernel-…/result.json`, check the three recovery fields described below. |
| Use a CPU model from OpenCode | `python3 -B install.py model-server --ram-gib 32 --vcpus 4 --run --open` | Open the dashboard, activate a GGUF, and test the generated OpenCode connection. [Model Server](MODEL-SERVER.md) |
| Check simulated devices | `python3 -B vm_smoke.py` | Check `camera_readback` and the device statuses in the report. [Simulator](ROBOT-SIMULATION.en.md) |
| Prepare a CPU training guest | `python3 -B install.py training-vm --ram-gib 20 --vcpus 4` | Add `--lora-payload` and `--run` with a prepared ISO when you are ready to train. [CPU training](CPU-TRAINING.en.md) |

## Robot X

Use Linux x86‑64, Python 3.12 or newer, GCC, GNU binutils, QEMU, qemu-img, and OVMF. For the test, access to /dev/kvm is required. The script creates an EFI image and a journal disk inside .runs and uses them in two separate guests.

~~~bash
git clone https://github.com/ZoriyAI/Robot-System.git
cd Robot-System
python3 -B boot_kernel.py
~~~

On Linux x86-64 without KVM access, execute `python3 -B boot_kernel.py --accel tcg`. TCG emulation is also used in [GitHub checks](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml). The artifact `robot-x-tcg-evidence` includes UART and a report of two cold boots.

Success signs in the console and the final result.json:

- ROBOT_USER_SYSCALL cpl=3 and ROBOT_CONSOLE_READY.
- The first guest saves a checkpoint event, marked item, and a note.
- The second guest reads the same disk. In the report, fields startup_checklist, session, and memory equal true.

### Manual Console

~~~bash
python3 -B boot_kernel.py --interactive
~~~

A new disk receives an initial list from [BOOT_CHECKLIST.md](../BOOT_CHECKLIST.md). Specify --instructions PATH for your own file with lines like "- [ ] Task".

| Command | Action |
| --- | --- |
| checklist | Show the startup list and marks |
| checklist pending | Show only unfinished tasks with the same IDs used by `done` |
| task-add TEXT | Add an item |
| done NUMBER | Mark an item as done |
| remember TEXT / memory | Save or read a note |
| checkpoint TEXT / resume | Write or read a session description |
| help / ticks / probe / exit | Help, timer, memory protection check, exit |

Ctrl+C ends the guest QEMU. Take the Guest state disk path from the output and reopen the created state.img:

~~~bash
python3 -B boot_kernel.py --interactive --state-disk .runs/ПРОГОН/state.img
~~~

### Memory Transfer and New Checklist Version

Stop the session. To transfer, create a new copy of the old disk. The command prints the path to the resulting `state.img`.

~~~bash
python3 -B boot_kernel.py --grow-state .runs/ПРОГОН/state.img
python3 -B boot_kernel.py --import-checklist .runs/ПРОГОН/state.img --instructions новый-чеклист.md
~~~

Import saves existing tasks, notes, and context. Into one copy, each checklist file can be imported once. A new disk can be opened with command `--interactive --state-disk` or from Studio's session list if the copy was created in its interface.

### Build Only

~~~bash
python3 -B install.py robot-x
~~~

## Training VM

Install Python, QEMU, xorriso, and `gpgv`. Use the amd64 Ubuntu Cloud Image in qcow2 format. Keep the `.img`, `SHA256SUMS`, and `SHA256SUMS.gpg` from one official release in the same directory. The installer verifies Canonical's signature before comparing the image SHA‑256. [Ubuntu Minimal for QEMU](https://cloud-images.ubuntu.com/minimal/releases/noble/release/) · [Ubuntu Server for VMware](https://cloud-images.ubuntu.com/noble/current/) · [Canonical verification guide](https://ubuntu.com/docs/public-images/public-images-how-to/verify-image-checksum/)

| Target Profile | Default image location, beside its two checksum files | Controller |
| --- | --- | --- |
| QEMU | .images/ubuntu-24.04-minimal-cloudimg-amd64.img | VirtIO |
| VMware | .images/vmware/noble-server-cloudimg-amd64.img | AHCI/SATA |

~~~bash
python3 -B install.py training-vm --ram-gib 30 --vcpus 4 --disk-gib 32
python3 -B install.py training-vm --hypervisor vmware --ram-gib 50 --vcpus 4
~~~

The installer prints the path to the run directory. Inside are VMDK, seed.iso, and profile.json. The VMware profile also generates training.vmx. For a custom image, pass --ubuntu-image PATH. If needed, pass a public SSH key via --ssh-key PATH.

To launch a ready offline LoRA package in QEMU, pass --lora-payload PATH --run. Assembling a package with a pinned model version, dependencies, and interpreting result.json are described in the [CPU training guide](CPU-TRAINING.en.md). The standard Ubuntu VMDK with SATA is verified in QEMU. Native verification depends on having VMware Workstation.
## Reproduce the MCP workflow

In Studio, open **Tools and measurements → Simulator check**, enable **Call a skill through MCP and recover the result in Robot X**, then select **Run the check**. The result shows the task ID, camera readback, and checkpoint after a cold boot. Keep Huihui unchecked to run the built-in action through MCP in the two guests. [GIF and receipt](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)
