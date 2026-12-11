# Viewfinder Studio · Installation and Workspace

[Русский](STUDIO.md) · [English documentation](README.md)

[GitHub](https://github.com/ZoriyAI/Robot-System) · [Public Demo](https://zoriyai.github.io/Robot-System/) · [CPU Benchmarks](BENCHMARKS.en.md) · [Console Launch](QUICKSTART.en.md)

## First Launch

1. Download **Viewfinder-Studio-linux-x86_64.zip** from the [releases](https://github.com/ZoriyAI/Robot-System/releases) and unpack it into a writable folder. The development option is shown in the [README](../README.md).
2. Open a terminal in the unpacked folder and launch `./start-studio.sh`. The browser will open the local address. To open manually, copy the address from the terminal.
3. In the **Утилиты и замеры → Готовность компьютера** (Utilities and Benchmarks → Readiness) section, check the environment. The machine needs Linux x86‑64, Python 3.12+, GCC, GNU binutils, QEMU, OVMF, and xorriso. Access to `/dev/kvm` is needed to launch guests. Readiness can also be checked with the `python3 -B studio.py --doctor` command.
4. Before launching Studio shows missing tools, OVMF, KVM, the Ubuntu image, and the checksum. If they are absent, the reason is indicated next to the button. Disk assembly for Robot X and the ISO is available without KVM.
5. For Robot X, open **Рабочее место** (Workspace) and select **Запустить новую сессию** (Start a new session). The original task list can be set in the **Installation** section. If not changed, [BOOT_CHECKLIST.md](../BOOT_CHECKLIST.md) is used.

Studio launches from a regular user, listens on `127.0.0.1`, and creates output files in `.runs`. The web interface works through the existing CLI. Stopping the server finishes the process running from it. Previously recorded disks and logs remain accessible. Only one active launch is allowed at a time.

Robot X launches from deeply nested installation folders. The QEMU monitor socket stays inside the run directory.

### Packages for Ubuntu 24.04 x86‑64

To assemble and launch both profiles, use the package manager. The command can be run manually with admin privileges.

~~~bash
sudo apt-get update
sudo apt-get install python3 gcc binutils qemu-system-x86 qemu-utils ovmf xorriso gpgv
~~~

Launching QEMU/KVM also requires virtualization to be enabled and the current user to have access to `/dev/kvm`. For assembling Robot X, Python, GCC, binutils, and qemu-img are sufficient. To assemble the ISO, add xorriso. Preparing the Ubuntu VMDK uses qemu-img, xorriso, and a verified Ubuntu image.

## Workspace and Utilities

| Feature | Action |
| --- | --- |
| Checklist | Add a task and press **Done** next to its name. The mark is read from the guest disk. |
| Notes | Save short single-line entries in the Robot X state disk. |
| Session Memory | Record what to continue, finish the current session, and reopen the needed one from the list. The guest reads the same `state.img`. |
| Diagnostics | Check KVM availability, the toolset, memory, and space. In the guest, you can reread the log, request timer ticks, and check for core memory read restrictions. |
| Simulator | Perform a protocol check for the camera and virtual drive limits in a separate Ubuntu VM. With the Huihui flag, a compatible server is used, already running on the host. |
| ISO | Assemble a bootable DVD or install a [ready ISO](ISO.en.md) into new virtual disks. |
| Results | View the LoRA table, download JSON measurements, or the result of a finished guest run. The full log expands under the status. |

New Robot X disks hold 1024 entries. An old log can be transferred via **Session Memory**. Studio saves a copy and adds it to the list of available sessions. In this same menu, you can import a new version of the checklist. The source disk is stored separately, along with previous marks and notes. The interface shows occupied space. An existing session can be reopened from Studio after a full app restart. Simultaneous access of multiple guests to one disk is forbidden by QEMU locking.

## Language and skills

The current source opens in English. Use **RU** or **EN** in the header to switch languages. The browser remembers your choice. The current Robot X screen, running guest, and unsaved form inputs stay in place.

1. Open **Skills** and select **Start simulator**. Studio starts a separate Ubuntu guest with a simulated camera and drive.
2. Select an installed skill and version. Choose **Run in simulator** to send that version to the authenticated task queue.
3. To edit a skill, choose **Copy into a draft**. Studio suggests the next version. Check the draft with the same validation as `robot_agent.py skill check`, then choose **Publish version**. Local versions live in `.runs/studio-skills/`.
4. In **Recent simulator tasks**, open the command and result. For an eligible failure, choose **Retry**. The old result stays visible alongside the new attempt's ID.

The **Stop simulator** button closes that guest. The live queue is displayed while its guest is available. [API and allowed skill operations](ROBOT-AGENTS.en.md) · [Chromium and QEMU/KVM receipt](STUDIO-SKILLS-RESULTS.json)

## Fine-Tuning

Select **Setup → CPU fine-tuning**. Select 20, 30, or 50 GiB, or enter a custom memory size. Set the number of vCPUs and the virtual disk size. **Download and verify Ubuntu** checks Canonical's signature and the image hash. Studio, the simulator, and Model Server can reuse the completed download. For a manual download, put `.img`, `SHA256SUMS`, and `SHA256SUMS.gpg` from the same release in one folder and enter the image path. A cached image with only a plain `SHA256SUMS` needs its matching signature, or a fresh download.

Select **Prepare training VM**. The run directory contains the VMDK and `seed.iso`. The VMware Workstation profile adds `training.vmx`. To launch LoRA via QEMU, add the prepared ISO and enable **Start training after setup**. After the guest finishes, a link to `result.json` appears under the run status. [Prepare the offline package](CPU-TRAINING.en.md)

Choose **Training recovery** and enter a checkpoint interval, then start training. When you cancel after a saved step, Studio lists the original disk under **Continue CPU training**. Select the run to continue. [Recovery steps and CLI commands](CPU-TRAINING.en.md#resume-interrupted-cpu-lora-training)

## First-run improvements

Beta.4 groups workspace, installation, and diagnostic tools into separate entry points. In an open Robot X session, the Checklist panel shows how many tasks are complete. The guest derives the count from the validated journal state, including after a cold restart.

Chromium sent **7 → 1** preflight requests after a single RAM edit with the initial checks complete. The startup checks still run for all operations. Starting a job still checks current prerequisites on the server. This comparison counts HTTP requests from Studio during a RAM edit.

- Browser regression: `npm --prefix tests/browser test -- --grep 'RAM preset|checklist progress'`.
- Real cold reboot and UART readback: `python3 -B boot_kernel.py --accel tcg`. The smoke check reads the progress before and after submitting and completing one task, then confirms the same count on a new boot from that disk.

## Standalone Linux launch

Extract the release ZIP in a writable folder. Run `./start-studio.sh` to open a local browser. Use **Setup** to create Robot X or an Ubuntu training VM, **Workspace** for the guest checklist and notes, and **Tools and measurements** for diagnostics. Studio opens in English by default. Use **RU** to switch to Russian. The web UI and QEMU execution target Linux x86‑64. Native VMware execution remains open on the compatibility roadmap.

## Launch Cancellation

The **Отменить запуск** (Cancel job) button is available during assembly, image loading, guest launch, and training. If Robot X is ready to take commands, Studio first requests a standard exit from the guest. If it hangs, it waits a limited time for completion, then stops its process group. The next launch is available after the stop finishes.

The **Cancelled** status means Studio processes are finished. Created files and the log are saved in the run directory along with `job-cancellation.json`. For a physical robot, a separate hardware emergency stop is needed.
