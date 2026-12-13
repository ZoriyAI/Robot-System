# Viewfinder Studio · Installation and Workspace

[Русский](STUDIO.md) · [English documentation](README.md)

[GitHub](https://github.com/ZoriyAI/Robot-System) · [Public Demo](https://zoriyai.github.io/Robot-System/) · [CPU Benchmarks](BENCHMARKS.en.md) · [Console Launch](QUICKSTART.en.md)

Start here to install Studio, prepare a virtual machine, or reopen a previous run. For the complete path from choosing a mode to checking its first result, see the [user guide](USER-GUIDE.en.md).

## First Launch

1. Download **Viewfinder-Studio-linux-x86_64.zip** from the [releases](https://github.com/ZoriyAI/Robot-System/releases) and unpack it into a writable folder. The development option is shown in the [README](../README.md).
2. Open a terminal in the unpacked folder and launch `./start-studio.sh`. The browser will open the local address. To open manually, copy the address from the terminal.
3. Open **Tools and measurements → Host prerequisites**. Typical local requirements are Linux x86‑64, Python 3.12+, GCC, GNU binutils, QEMU, OVMF, `xorriso`, and `gpgv` for Ubuntu image verification. Studio checks whether the current user can access `/dev/kvm` to start accelerated guests. You can see the same check with `python3 -B studio.py --doctor`.
4. Check the message beside the operation you want. A build can be ready while a guest launch still needs KVM or a signed Ubuntu image. For building the Robot X disk or ISO, Studio can work without KVM.
5. Open **Workspace → Start a new session** to try Robot X. In **Setup**, you can replace the startup checklist. New sessions use the current Studio language. See the [English](../BOOT_CHECKLIST.md) and [Russian](../BOOT_CHECKLIST.ru.md) starter lists.

Studio launches from a regular user, listens on `127.0.0.1`, and creates output files in `.runs`. The web interface works through the existing CLI. Stopping the server finishes the process running from it. Previously recorded disks and logs remain accessible. Only one active launch is allowed at a time.

Robot X launches from deeply nested installation folders. The QEMU monitor socket stays inside the run directory.

### Packages for Ubuntu 24.04 x86‑64

To assemble and launch both profiles, use the package manager. The command can be run manually with admin privileges.

~~~bash
sudo apt-get update
sudo apt-get install python3 gcc binutils qemu-system-x86 qemu-utils ovmf xorriso gpgv
~~~

Launching QEMU/KVM also requires virtualization to be enabled and the current user to have access to `/dev/kvm`. For assembling Robot X, Python, GCC, binutils, and qemu-img are sufficient. To assemble the ISO, add xorriso. Preparing the Ubuntu VMDK uses qemu-img, xorriso, and a verified Ubuntu image.

### Packages for Fedora 45 x86‑64

~~~bash
sudo dnf install python3 gcc binutils qemu-system-x86-core qemu-img edk2-ovmf xorriso gnupg2-verify
python3 -B studio.py --doctor
~~~

The launcher accepts Fedora's matching `OVMF_CODE_4M.qcow2` and `OVMF_VARS_4M.qcow2` files. It opens the code read-only and copies the variables for each VM run. We verified the actual Fedora 45 package signature and UEFI pair, then ran Robot X, the Ubuntu simulator and CPU training under QEMU on an Ubuntu host. A first full launch on an independent Fedora system remains open. [Firmware proof](FEDORA-FIRMWARE-RESULTS.json) · [Fedora OVMF](https://packages.fedoraproject.org/pkgs/edk2/edk2-ovmf/fedora-45-updates.html) · [First-run reporting](https://github.com/ZoriyAI/Robot-System/discussions/86)

## Workspace and Utilities

| Feature | Action |
| --- | --- |
| Checklist | Add a task and mark it complete. Close the session and reopen the same disk to see the saved mark. |
| Notes | Save short single-line entries in the Robot X state disk. |
| Session memory | Enter a note under **What to resume**, choose **Save checkpoint**, then reopen that run from **Saved session**. The guest reads the same `state.img`. |
| Diagnostics | Check prerequisites on your computer. With Robot X open, you can also reread its state disk, check the guest timer, and verify that the console cannot read protected kernel memory. |
| Simulator | Test a virtual camera and drive in a separate Ubuntu VM. Use the optional Huihui checkbox only when that local service is already running. |
| ISO | Assemble a bootable DVD or install a [ready ISO](ISO.en.md) into new virtual disks. |
| Results | Open **Run log** to see what happened. Download a completed run to inspect its measurements, saved state, or reported error. |

New Robot X disks hold 1024 entries. An old log can be transferred via **Session Memory**. Studio saves a copy and adds it to the list of available sessions. In this same menu, you can import a new version of the checklist. The source disk is stored separately, along with previous marks and notes. The interface shows occupied space. An existing session can be reopened from Studio after a full app restart. Simultaneous access of multiple guests to one disk is forbidden by QEMU locking.

## Open the cluster panel from Studio

In **Setup**, find **Connect computers that run models** and select **Open cluster panel**. Studio prepares a local Main and opens it. Choose **Add Node** to connect a machine you can access over SSH. The form shows the forwarding key and asks you to verify the server fingerprint. The generated key line blocks SSH command and shell sessions. When you close Studio, this Main stops and keeps its settings, local address and keys in the unpacked workspace.

On a fresh ZIP on Linux, the first click opened Main in 0.256 seconds. We also checked both languages at 390 and 1440 CSS pixels and verified the settings and address remained after restarting Studio. [Recorded test](STUDIO-OPEN-MAIN-RESULTS.json) · [English GIF](assets/studio-open-main.en.gif) · [Connect a Node](MODEL-CLUSTER.en.md)

## When KVM is unavailable

For the Ubuntu simulator, select **TCG · CPU emulation** in Tools and results or Skills. [Choose a simulator mode and read its startup report](ROBOT-SIMULATION.en.md#when-the-simulator-is-still-starting).

Open **Tools and measurements → Host prerequisites**, select **Check again**, and read the KVM line. Choose **Save host report** to capture the reason, available memory and installed tools. The same fields are available from `python3 -B studio.py --doctor`.

| You see | Next step |
| --- | --- |
| Device missing | In a VM, ask the provider whether it exposes nested virtualization. On a physical computer, check that hardware virtualization is enabled in firmware. |
| You lack access | Compare `ls -l /dev/kvm` and `id`. Ask your system administrator to grant your account access to KVM, sign out and back in, then rerun the check. |
| Driver unavailable | The device could not answer the KVM API query. Check with your administrator or provider. A readable device entry alone does not prove it works. |
| KVM responded | Start your selected VM and watch its separate readiness checks. |

You can still prepare a Robot X ISO without KVM. For a deliberate software-emulated Robot X boot on Linux, run `python3 -B boot_kernel.py --accel tcg` with QEMU and OVMF installed. Studio reports the missing KVM requirement for its live VM buttons. Generating a VMware configuration and validating a native VMware boot are separate steps. [Quick start](QUICKSTART.en.md#robot-x) · [KVM API reference](https://docs.kernel.org/virt/kvm/api.html)

## Filter unfinished tasks

In **Robot X workspace**, select **Show only unfinished tasks**. Completed tasks are hidden from the checklist, and the progress bar continues to show the count for the whole saved list. Clear the filter to view completed items. Task IDs remain the same when you reopen the disk. The console command is `checklist pending`.

In the live check, Studio showed two pending tasks after marking the first of three complete. Reopening the saved disk preserved all three marks. A new entry used its journal ID in both views. [Report](ROBOT-X-PENDING-RESULTS.json) · [Phone view](assets/robot-x-pending.en.png)

### When Robot X cannot confirm a save

Studio keeps the text in the form until the guest confirms the write. If the save is uncertain, Studio shows the warning beside the form. Stop the guest, reopen the same session and look for the entry before retrying. An uncertain write can still reach disk. The latest open of a disk is the entry you will see in the session picker.

The live VirtIO check throttled writes on a disposable test disk. The form retained the draft and displayed the warning in English and Russian. Reopening the same disk returned the earlier confirmed note. [Before and after](STUDIO-JOURNAL-WRITE-RESULTS.json) · [Robot X journal replay](https://zoriyai.github.io/Robot-System/#journal-write-replay)

## Language and skills

The current source opens in English. Use **RU** or **EN** in the header to switch languages. The browser remembers your choice. The current Robot X screen, running guest, and unsaved form inputs stay in place.

1. Open **Skills** and select **Start simulator**. Studio starts a separate Ubuntu guest with a simulated camera and drive.
2. Select an installed skill and version. Choose **Run in simulator** to send that version to the authenticated task queue.
3. To edit a skill, choose **Copy into a draft**. Studio suggests the next version. Check the draft with the same validation as `robot_agent.py skill check`, then choose **Publish version**. Local versions live in `.runs/studio-skills/`.
4. In **Recent simulator tasks**, open the command and result. For an eligible failure, choose **Retry**. The old result stays visible alongside the new attempt's ID.

The **Stop simulator** button closes that guest. The live queue is displayed while its guest is available. [API and allowed skill operations](ROBOT-AGENTS.en.md) · [Chromium and QEMU/KVM receipt](STUDIO-SKILLS-RESULTS.json) · [Matching Studio and MCP task ID](STUDIO-MCP-SHARED-QUEUE-RESULTS.json)

## Fine-Tuning

Select **Setup → CPU fine-tuning**. Select 20, 30, or 50 GiB, or enter a custom memory size. Set the number of vCPUs and the virtual disk size. **Download and verify Ubuntu** checks Canonical's signature and the image hash. Studio, the simulator, and Model Server can reuse the completed download. For a manual download, put `.img`, `SHA256SUMS`, and `SHA256SUMS.gpg` from the same release in one folder and enter the image path. A cached image with only a plain `SHA256SUMS` needs its matching signature, or a fresh download.

Select **Prepare training VM**. The run directory contains the VMDK and `seed.iso`. The VMware Workstation profile adds `training.vmx`. To launch LoRA via QEMU, add the prepared ISO and enable **Start training after setup**. After the guest finishes, a link to `result.json` appears under the run status. [Prepare the offline package](CPU-TRAINING.en.md)

Follow optimizer steps and input tokens per second in **Latest run**. Studio also shows preparation, evaluation and adapter reload. [Live recording and report](CPU-TRAINING.en.md#follow-the-optimizer-in-studio)

Choose **Training recovery** and enter a checkpoint interval, then start training. When you cancel after a saved step, Studio lists the original disk under **Continue CPU training**. Select the run to continue. [Recovery steps and CLI commands](CPU-TRAINING.en.md#resume-interrupted-cpu-lora-training)

## First-run improvements

Beta.4 groups workspace, installation, and diagnostic tools into separate entry points. In an open Robot X session, the Checklist panel shows how many tasks are complete. The guest derives the count from the validated journal state, including after a cold restart.

Chromium sent **7 → 1** preflight requests after a single RAM edit with the initial checks complete. The startup checks still run for all operations. Starting a job still checks current prerequisites on the server. This comparison counts HTTP requests from Studio during a RAM edit.

- Browser regression: `npm --prefix tests/browser test -- --grep 'RAM preset|checklist progress'`.
- Real cold reboot and UART readback: `python3 -B boot_kernel.py --accel tcg`. The smoke check reads the progress before and after submitting and completing one task, then confirms the same count on a new boot from that disk.

## Standalone Linux launch

Extract the release ZIP in a writable folder. Run `./start-studio.sh` to open a local browser. Use **Setup** to create Robot X or an Ubuntu training VM, **Workspace** for the guest checklist and notes, and **Tools and measurements** for diagnostics. Studio opens in English by default. Use **RU** to switch to Russian. The web UI and QEMU execution target Linux x86‑64. Native VMware execution remains open on the compatibility roadmap.

## Launch Cancellation

**Cancel job** is available during assembly, downloads, guest launch, and training. If Robot X is ready to take commands, Studio first requests a normal exit. It waits for a limited period, then stops the job's processes if needed. You can start the next job after cancellation completes.

The **Cancelled** status means Studio processes are finished. Created files and the log are saved in the run directory along with `job-cancellation.json`. For a physical robot, a separate hardware emergency stop is needed.
