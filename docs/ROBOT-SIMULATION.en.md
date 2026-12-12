# Robot simulation · Robot simulator and API

[Русский](ROBOT-SIMULATION.md) · [English documentation](README.md)

[Documentation](README.md) · [Architecture](ARCHITECTURE.en.md) · [Tasks, Skills, and MCP](ROBOT-AGENTS.en.md)

The stand runs in a separate Ubuntu guest. To launch it, you need QEMU/KVM, OVMF, xorriso, and a verified Minimal image described in the [instructions](QUICKSTART.en.md). Launching with --ollama uses a live local Huihui on 127.0.0.1:18088. A standard launch reproduces a protocol test with a fixed command.

~~~bash
python3 -B vm_smoke.py
python3 -B vm_smoke.py --ollama
~~~

The guest API uses a loopback passthrough on the PC. For manual work, leave the stand in --serve mode with a chosen port. The output will display a run catalog with an api-url and api-token. Do not expose the token or the guest disk image.

~~~bash
python3 -B vm_smoke.py --ollama --serve --api-port 18787
export RUN_DIR=.runs/ПРОГОН
printf 'Authorization: Bearer %s\n' "$(cat "$RUN_DIR/api-token")" |
  curl --fail-with-body --header @- "$(cat "$RUN_DIR/api-url")/openapi.json"
~~~

| Route | Purpose |
| --- | --- |
| GET /v1/devices | Registry of capabilities, states, and device generations |
| GET /openapi.json | OpenAPI 3.1 contract for the current profile |
| POST /v1/devices/{id}/actions/{operation} | Execute an action with fields `generation`, `arguments`, and `snapshot_id`. For `drive.emergency_stop`, only `generation` and `arguments` are passed. |

Each inventory request receives distinct `snapshot_id`, `revision`, and `expires_at`. The validity period is 45 seconds. Reading the inventory by another client does not extend it. Reconnecting a device invalidates previous snapshots. Operations on a single device execute sequentially. A virtual emergency stop is available via a direct HTTP call during other operations and without a snapshot. For this, authorization and the current drive generation are still required.

The boundaries of the virtual drive are visible in the `workspace` field of the inventory. The trajectory is limited to 0–8 meters, with one step being 0.5 meters. If a subsequent step goes out of bounds, HTTP 409 returns `outside_workspace` and the actual position. The coordinate is preserved.

The receipt covers two sequential checks. First, the emergency stop holds the drive at 0 m. After a separate operator reset, the test advances to 8 m and verifies that the next step is rejected. The test reconnects the camera at the end. HTTP 409 in `stale_generation_status` shows that the API rejected a command addressed to its old generation.

A confirmed run changed the virtual camera resolution to 640×480 and read it via the same API. A movement command with an unpermitted argument ended with an error, leaving the drive at point 0 meters. Without a token, a 401 is returned; for a disconnected device, 404; for an outdated generation, 409. [Numeric result](DEVICE-VALIDATION.json)

For a physical robot, a specific board profile and an independent stop check will be required. In the current stand, the camera and drive are virtual.

## When the simulator is still starting

In Studio, open **Tools and results → Simulator check** for a full camera and drive check, or **Skills** to keep an interactive guest running. Use **Virtualization → KVM** when hardware acceleration is available. Use **TCG** for CPU emulation on a Linux x86‑64 system without KVM.

Watch **Latest run** for the current phase. The panel can show a connecting QEMU control socket, the guest kernel starting, Ubuntu configuring the VM, or the ready stage before the API checks finish. Once the report link appears, **Download startup report** saves the latest observed phase, timings and Ubuntu image checksum. On a stalled run, share the report and describe which operation you started. It contains no guest serial text or access keys.

The actual Studio checks reached guest readiness in 11.877 s for KVM and 117.237 s for TCG. The KVM guest served Skills and stopped cleanly. The TCG run passed the full fixed API checks. A separate collection contains 42 TCG starts from 21 selected successful GitHub Actions runs, with the same signed Ubuntu image. Median readiness was 114.785 s, with a range from 91.366 to 158.858 s. A failing run with stage data is still needed for [issue #37](https://github.com/ZoriyAI/Robot-System/issues/37). [Real Studio sessions](STUDIO-SIMULATOR-STARTUP-RESULTS.json) · [Hosted receipts](HOSTED-SIMULATOR-STARTUP.json)

Start with KVM if the host or virtual machine gives you access to hardware virtualization. Studio's **Host checks** reports whether it can use KVM. From a checkout, use `python3 -B vm_smoke.py --accel tcg` for the simulator API test on a Linux host without KVM. TCG emulates the CPU, so allow several minutes for boot and diagnostics.

The local QEMU control socket can open while Ubuntu is still starting. Wait for the guest's ready message and the subsequent API check. The QEMU control socket has its own deadline of around ten seconds. After connecting, the test waits up to 120 seconds in KVM or 240 seconds in TCG for the guest to report ready. After a timeout, inspect `.runs/<run>/startup.json`. The `stage` field tells you whether QEMU accepted the control connection. The fixed console markers show which parts of Ubuntu startup appeared in the last 256 KiB of console output. They give a starting point for investigation. An empty marker list means the scan found none in that tail.

The `outcome` field tells you whether the whole check passed. If `stage` is `ready` and `outcome` is `failed`, `verification_phase` identifies what happened after Ubuntu started. The negative fixture supplied a deliberately incorrect expected API result. The real KVM guest shut down, then the report recorded `check_contract` and `failed` while retaining the readiness time. The two earlier hosted failures only printed `timed out`. Five new local pairs on the same signed image produced 5/5 valid API checks in each accelerator. Median time to guest readiness was 11.744 s in KVM and 123.554 s in TCG, with ranges of 11.194–12.228 s and 118.667–125.249 s. The existing limits stay in place while we look for a failing hosted receipt. [New and historical evidence](UBUNTU-STARTUP-PHASE-RESULTS.json)

| Accelerator | Boots and API checks | Guest ready, median | Range |
| --- | ---: | ---: | ---: |
| KVM | 5 / 5 | 10.201 s | 9.436–10.536 s |
| TCG | 5 / 5 | 111.152 s | 104.734–112.695 s |

Measured on a single Linux i5-13400F host with alternating fresh Ubuntu 24.04 guests, one vCPU, 1 GiB RAM, and the same Canonical-signed image. These timings end at the guest's ready message; device checks run afterwards. [All runs](UBUNTU-SIMULATOR-STARTUP.json) · [Intermittent Ubuntu startup investigation](https://github.com/ZoriyAI/Robot-System/issues/37)

To repeat, first verify the Ubuntu image and create `.runs`. Choose a new output filename on each run.

~~~bash
mkdir -p .runs
python3 -B benchmark_ubuntu_startup.py --repetitions 5 --output .runs/ubuntu-startup-series.json
~~~

## Replay a simulator refusal

Open **Skills → Recent simulator tasks** to read the reason and results. For the tested refusal codes, the task details include this command to exercise the examples in a new disposable guest with a signed Ubuntu image.

~~~bash
python3 -B vm_smoke.py --rejections-output .runs/robot-rejections.json
~~~

The command uses the same simulated API and records invalid arguments, a workspace limit, an engaged stop, a removed device, an old device generation and an expired snapshot. It checks the drive position after the rejected command. Run identity and timestamps are recorded separately from the stable result digest. Three independent KVM guests produced the same digest. [Rejection receipts](SIMULATOR-REJECTIONS-RESULTS.json)

## Reproduce API validation

Use the verified Ubuntu image from the [quick start guide](QUICKSTART.en.md). The default scenario uses a fixed action selection. The guest executes it through the standard HTTP API.

~~~bash
python3 -B vm_smoke.py --accel tcg --check-validation docs/DEVICE-VALIDATION.json \
  --validation-output .runs/device-validation.json
~~~

Pass `--ollama` to use the local Huihui model. To refresh the published receipt, use `--validation-output docs/DEVICE-VALIDATION.json` without the comparison flag. The receipt includes the commit, time, image checksum, and observed responses. Access tokens and local paths stay out of the receipt. CI compares the API results across TCG and KVM runs.
