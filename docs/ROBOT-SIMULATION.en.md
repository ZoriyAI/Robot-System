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

## Reproduce API validation

Use the verified Ubuntu image from the [quick start guide](QUICKSTART.en.md). The default scenario uses a fixed action selection. The guest executes it through the standard HTTP API.

~~~bash
python3 -B vm_smoke.py --accel tcg --check-validation docs/DEVICE-VALIDATION.json \
  --validation-output .runs/device-validation.json
~~~

Pass `--ollama` to use the local Huihui model. To refresh the published receipt, use `--validation-output docs/DEVICE-VALIDATION.json` without the comparison flag. The receipt includes the commit, time, image checksum, and observed responses. Access tokens and local paths stay out of the receipt. CI compares the API results across TCG and KVM runs.

## Startup diagnostics

In current source checkouts, each launched simulator VM writes `.runs/<run>/startup.json` when the run exits. It records the verified image SHA-256, accelerator, seconds from QEMU launch to the control socket and validated guest readiness, readiness timeout, last observed stage, and the QEMU exit code before cleanup. A null milestone timing means it was not reached. `run_elapsed_seconds` includes the rest of the run, not just startup. The `failure` field describes startup failures only; a ready guest can still fail later API checks.

The optional serial markers are fixed labels detected in the final 256 KiB of the local console log, not a complete boot trace or a definitive diagnosis. Raw console output, QEMU logs, tokens, paths and disks are not included in this public startup receipt. CI retains startup receipts on success and failure under `ubuntu-boot-diagnostics`. Review raw local logs privately when more detail is needed. Compare repeated KVM and TCG runs separately; no startup speedup or change to the existing timeout is claimed.
