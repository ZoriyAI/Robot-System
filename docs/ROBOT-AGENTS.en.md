# External Tasks, Skills, and MCP

[Русский](ROBOT-AGENTS.md) · [English documentation](README.md)

[Simulator](ROBOT-SIMULATION.en.md) · [Roadmap](ROADMAP.en.md)

These scenarios run in the Ubuntu simulator. Robot X stores its own tasks, notes, and checklist versions on a separate VirtIO disk.

## Task Queue via API

Launch `python3 -B vm_smoke.py --serve`. Take the address from file `api-url`, the token from `api-token`, the device generation, and `snapshot_id` from `GET /v1/devices`. Both API contracts, the task queue, and device actions can be read via `GET /openapi.json`.

| Request | Result |
| --- | --- |
| `POST /v1/tasks` | HTTP 202 and a saved record with an ID. The body contains `request_id` (UUID), `device_id`, `generation`, `snapshot_id`, `operation`, and `arguments`. |
| `GET /v1/tasks/{id}` | `accepted`, `running`, `cancelling`, `cancelled`, `succeeded`, `failed`, or `interrupted`. In a completed record, there is a result or an error. |
| `POST /v1/tasks/{id}/cancel` | A request without a body. A pending task is cancelled immediately. An executing task transitions to `cancelling` before the adapter commits a change, then the adapter confirms the cancellation. A retry returns the current record. An emergency stop cannot be cancelled. |
| Retry POST with the same ID and action | Returns the already saved record, even when updating `snapshot_id`. Changing the device, generation, operation, or arguments returns HTTP 409. |

Completed records remain in SQLite upon process restart with the same `--task-db`. Tasks interrupted before a result is recorded receive `interrupted`. For an interrupted reviewed simulator operation, `GET /v1/tasks/{id}` now includes a `retry` object with the original device, generation, operation, arguments, and `outcome_unknown: true`. The previous effect might already have happened. After reviewing the current device state, request a fresh inventory and explicitly send `POST /v1/tasks/{id}/retry` with a new `request_id`, current `generation`, and `snapshot_id`. The server uses the original arguments and normal queue/lease checks. Reuse the new UUID for transport retries; a different UUID means a separate deliberate attempt. The old receipt is unchanged. Only the five reviewed virtual operations listed below are eligible; no movement, stop, or reset is retried. Studio's retry button is separate work (#42). This API change is a source candidate pending CI.

Device capabilities return `task_timeout_seconds`. The simulation gives 5 seconds for work before an adapter commits a change. Upon exceeding this, the adapter returns `adapter_timeout` at the next checkpoint. Operations that have already changed the state finish with the saved outcome. The queue holds up to 10,000 IDs and responds with HTTP 429 upon attempting to create a new ID once filled. History and retries of previous requests are available in the original database. For a new session, choose another file `--task-db`.

## Versioned Skills

A skill names a single action, its arguments, and the target device. Beta limits skills to an explicit set of virtual camera operations and diagnostics or virtual drive planning.

### Model operation policy

Skills and MCP expose only these simulator operations.

| Operation | Effect |
| --- | --- |
| `camera.status` | Read the virtual camera mode. |
| `camera.set_mode` | Select one of the supported virtual camera modes. |
| `drive.status` | Read the virtual drive position. |
| `drive.safety_status` | Read the virtual emergency stop state. |
| `drive.plan_to` | Calculate a route inside the workspace. Planning does not execute movement. |

The operator uses a separate authorized call to engage or reset the stop. The model cannot call `drive.emergency_stop`, `drive.reset_stop`, or `drive.move`. Expanding the list requires a dedicated commit with its rationale and an update to both versions of the policy. CI matches the documented lists against the code and checks that movement and stop operations are rejected.

~~~bash
python3 -B robot_agent.py skill check skills/camera-status.r1.json
python3 -B robot_agent.py mcp tools
~~~

For a new version, copy the example to a draft, increase `version`, and edit the description and arguments. Publish the local file with command `python3 -B robot_agent.py skill create draft.json --skills-dir /path/to/skills`. Names and version numbers are checked; publishing an existing number ends with an error.

## MCP for a Model or External Agent

Sitting atop the guest HTTP API is a stdio server on the official Python SDK. Install dependencies in a separate environment or run via uv.

~~~bash
uv run --no-project --python 3.12 --with-requirements requirements-mcp.txt   python -B robot_agent.py mcp serve   --api-url-file /path/to/run/api-url --api-token-file /path/to/run/api-token
~~~

Specify the same command in the MCP-client settings. `devices` reads the guest's capabilities, `skills` shows current versions, `submit_skill` queues the selected version, and `task_status` returns the saved response. In the test, the official SDK client called `camera-status.r1` via the MCP process, read the final status, and obtained the camera mode from the Ubuntu VM.

The server uses a token file and the guest address on `127.0.0.1`. For network access, a separately allowed authentication and placement scheme is needed. [SDK Transport Documentation](https://py.sdk.modelcontextprotocol.io/run/)
### Recover the result in Robot X

Studio's integrated workflow submits one MCP task, reads back the result from Ubuntu, and writes its UUID to the Robot X journal. A cold boot from the same disk verifies the saved result. [Instructions and recording](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)
