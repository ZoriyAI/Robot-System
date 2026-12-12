# Robot X and CPU LoRA · Working Examples

[Русский](DEMONSTRATIONS.md) · [English documentation](README.md)

[Quick Start](QUICKSTART.en.md) · [Studio](STUDIO.en.md) · [Install ISO](ISO.en.md) · [Raw Values of Two Records](DEMONSTRATION-RESULTS.json)

The GIFs from December 11, 2026, were edited from the output of real QEMU/KVM guests. Pauses are shortened and local paths replaced with examples. The checksums and measurements come from the recorded runs.

## First Studio launch and cold reopen

The short tour follows actual Chromium screens on Linux. Studio checked KVM, launched Robot X, and saved a completed task, note and session text. A second VM read the same data from the saved disk. A separate fresh session verified the Russian starter checklist. The clip is edited to 20 seconds. Installation and boot have their own durations.

[GIF](assets/studio-first-launch.en.gif) · [MP4](assets/studio-first-launch.mp4) · [JSON](STUDIO-FIRST-LAUNCH-RESULTS.json)

## Robot X · Preserve Work and Restore It

Click **Start New Session** in [Studio](STUDIO.en.md) or open the guest console with command `python3 -B boot_kernel.py --interactive`. Below is a abridged transcript of the first recording.

~~~text
robot> task-add Проверка 40156092
saved #4
robot> remember Заметка 40156092
saved #5
robot> checkpoint Сессия 40156092
saved #6
robot> done 4
saved #7
~~~

Re-open the same disk via Studio or by passing `--state-disk .runs/<run>/state.img`. After a cold boot, the completed item and saved session appear. Command `memory` returned the same note.

~~~text
[x] #4 Проверка 40156092
resume: Сессия 40156092
robot> memory
memory: Заметка 40156092
~~~

[Cold Boot and Restoration in GitHub Actions](https://github.com/ZoriyAI/Robot-System/actions/workflows/source-check.yml)

## CPU LoRA · Train and Reload an Adapter

The current Viewfinder Studio replay shows the stages captured in Chromium from a 20 GiB Training VM. The final counters of 24 steps and 5,544 input tokens also appear in its downloaded report. The clip joins recorded screens and shortens the wait. [Current GIF](assets/studio-training-live.en.gif) · [MP4](assets/studio-training-live.en.mp4) · [Run receipt](STUDIO-TRAINING-LIVE-RESULTS.json)

Prepare an ISO with Qwen2.5‑0.5B following the [training guide](CPU-TRAINING.en.md). Boot the guest with 20 GiB of RAM and four vCPUs.

~~~bash
python3 -B install.py training-vm --ram-gib 20 --vcpus 4 \
  --run --lora-payload /path/to/lora-cpu.iso
~~~

The recording shows four actual epochs and 32 steps. Training time was **47.156 s**, with a speed of **180.7 input tokens/s**. After loading the saved adapter, accuracy reached **24 out of 32** versus **14 out of 32** before training. Parameters and hashes of this demo are published in JSON. The main series of measurements describes its conditions and repeats separately. [Measurements and Methodology](BENCHMARKS.en.md)
## MCP and Robot X · Recover a task result

[![MCP camera action, virtual emergency stop, and cold recovery of the same Robot X task](assets/mcp-workflow-preview.en.gif)](WORKFLOW-RESULTS.json)

Open Studio and select **Tools and measurements → Simulator check**. Enable **Call a skill through MCP and recover the result in Robot X**. Select the local Huihui checkbox to use the model. The workflow needs a verified Ubuntu image, QEMU/KVM, and the Python MCP SDK. Studio can use an installed SDK or fetch the dependencies through `uv` for this run.

~~~bash
python3 -B vm_smoke.py --integrated --ollama
~~~

The beta.5 QEMU run called `camera-640x480.r1` over MCP and verified the change from 320×240 to 640×480. The virtual drive generated a plan for 1.2 m. After the operator engaged the stop, the drive stayed at 0 m and rejected a movement request with HTTP 409. Robot X recorded the task ID and result. A cold boot from the same disk recovered the checklist, note, and checkpoint. [Workflow receipt](WORKFLOW-RESULTS.json)

Run the same workflow with a fixed action from a current checkout. CI checks the results and publishes `workflow-evidence`.

~~~bash
python3 -B vm_smoke.py --integrated --accel tcg \
  --check-workflow docs/WORKFLOW-RESULTS.json --workflow-output .runs/workflow-evidence.json
~~~

## Model Server · Configure and compare

[Walk through the live panel](assets/model-server-setup-preview.en.gif) · [Compare the N‑gram settings](assets/model-server-speed-preview.en.gif) · [Watch the parallel agent task](assets/model-agent-comparison.en.gif) · [Read the results](MODEL-SERVER-DESIGN.md)


## Robot X console recovery

The short replay uses text from a real QEMU/KVM serial capture. It shows the preserved state, one controlled invalid instruction in the test build, a working command after restart, and the stop on a second exception. Screen timing was edited for readability. [Watch the MP4](https://zoriyai.github.io/Robot-System/robot-x-console-recovery.mp4) · [Open the GIF](https://zoriyai.github.io/Robot-System/robot-x-console-recovery.gif) · [QEMU results](ROBOT-X-CONSOLE-RECOVERY-RESULTS.json)

## How the showcase uses JavaScript

| Section | Interaction |
| --- | --- |
| Studio and Robot X | Real screenshots and recordings load as ordinary media. Motion mini changes the active preview and boot step after user input. |
| Model Server | Chart.js compares CPU thread counts on the measured models. It initializes on opening the comparison. The numeric list is pre-rendered, including missing measurements. |
| OpenCode and Training VM | Measured OpenCode timings switch between total time and largest request. Training comparisons have visible HTML numbers and native video controls. |
| Cluster | Use the manual stage selector alongside the independent GIF. Motion mini marks stage changes, with reduced motion available. |
| Site navigation | Native links, disclosures, language controls, and hash links work with the static site. |

The showcase carries its vendor JavaScript locally. The latest repository traffic reads returned zero recorded views and clones. User growth figures, model speed and training measurements have separate sources. [Chart.js integration](https://www.chartjs.org/docs/latest/getting-started/integration.html) · [Motion animate](https://motion.dev/docs/animate) · [Published showcase](https://zoriyai.github.io/Robot-System/)
