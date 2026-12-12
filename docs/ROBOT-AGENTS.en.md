# External Tasks, Skills, and MCP

[Русский](ROBOT-AGENTS.md) · [English documentation](README.md)

[Simulator](ROBOT-SIMULATION.en.md) · [Roadmap](ROADMAP.en.md)

These scenarios run in the Ubuntu simulator. Robot X stores its own tasks, notes, and checklist versions on a separate VirtIO disk.

## Task Queue via API

Launch `python3 -B vm_smoke.py --serve`. Take the address from file `api-url`, the token from `api-token`, the device generation, and `snapshot_id` from `GET /v1/devices`. Both API contracts, the task queue, and device actions can be read via `GET /openapi.json`.

| Request | Result |
| --- | --- |
| `POST /v1/tasks` | HTTP 202 and a saved record with an ID. The body contains `request_id` (UUID), `device_id`, `generation`, `snapshot_id`, `operation`, and `arguments`. |
| `GET /v1/tasks` | Up to 50 recent receipts with their saved commands. |
| `GET /v1/tasks/{id}` | `accepted`, `running`, `cancelling`, `cancelled`, `succeeded`, `failed`, or `interrupted`. In a completed record, there is a result or an error. |
| `POST /v1/tasks/{id}/cancel` | A request without a body. A pending task is cancelled immediately. An executing task transitions to `cancelling` before the adapter commits a change, then the adapter confirms the cancellation. A retry returns the current record. An emergency stop cannot be cancelled. |
| Replay the original POST with the same ID | Returns the saved record, including when the caller refreshes `snapshot_id`. Changing the device, generation, operation, or arguments returns HTTP 409. |
| `POST /v1/tasks/{id}/retry` | Send an empty body. HTTP 202 returns the one new attempt with `retry_of`. Concurrent calls and later replays return the same attempt ID. The original receipt includes `retry.attempt_id`. |

Completed records remain in SQLite upon process restart with the same `--task-db`. Tasks interrupted before a result is recorded receive `interrupted`. Retry is explicit and available for failed or interrupted simulator reads, route planning, and absolute camera mode assignment. It keeps the command and arguments and obtains a fresh lease for the same device generation. If the device was replaced, the service returns HTTP 409. [Viewfinder Studio workflow](STUDIO.en.md#language-and-skills)

Device capabilities return `task_timeout_seconds`. The simulation gives 5 seconds for work before an adapter commits a change. Upon exceeding this, the adapter returns `adapter_timeout` at the next checkpoint. Operations that have already changed the state finish with the saved outcome. The queue holds up to 10,000 IDs and responds with HTTP 429 upon attempting to create a new ID once filled. History and retries of previous requests are available in the original database. For a new session, choose another file `--task-db`.

## Versioned Skills

A skill names a single action, its arguments, and the target device. The current preview limits skills to an explicit set of virtual camera operations and diagnostics or virtual drive planning.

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

Sitting atop the guest HTTP API is a stdio server on the official Python SDK. On Linux x86-64, install the CPython 3.12 wheel lock in a separate environment. GitHub Actions uses the same lock.

~~~bash
python3.12 -m venv .venv-robot
.venv-robot/bin/python -m pip install --require-hashes --only-binary :all: -r requirements-mcp-linux-x86_64.lock
.venv-robot/bin/python -B robot_agent.py mcp serve \
  --api-url-file /path/to/run/api-url --api-token-file /path/to/run/api-token
~~~

Specify the same command in the MCP-client settings. `devices` reads the guest's capabilities, `skills` shows current versions, `submit_skill` queues the selected version, and `task_status` returns the saved response. In the test, the official SDK client called `camera-status.r1` via the MCP process, read the final status, and obtained the camera mode from the Ubuntu VM.

The dashboard and an external MCP client use the same task queue. To list and invoke a version you published in Studio, add `--skills-dir /path/to/Robot-System/.runs/studio-skills` to the MCP command and point it to the same running simulator. Studio published and ran camera skill r2, then the MCP client submitted that version with the same task ID and read the saved 640×480 result. The queue still contained three records. [Live Studio and MCP check](STUDIO-MCP-SHARED-QUEUE-RESULTS.json)

The server uses a token file and the guest address on `127.0.0.1`. For network access, a separately allowed authentication and placement scheme is needed. [SDK Transport Documentation](https://py.sdk.modelcontextprotocol.io/run/)
### Diagnose a connection that cannot list tools

Use the same Python environment and two files from the running simulator. If your client starts the bridge with a custom skills directory, use the same option here.

~~~bash
.venv-robot/bin/python -B robot_agent.py mcp doctor \
  --api-url-file /path/to/run/api-url --api-token-file /path/to/run/api-token
~~~

A ready report shows the Python and MCP versions, the four discovered tools, and how many virtual devices answered. An error report gives the last completed checks, the failed stage and one next action. The tool checks the real stdio session and reads the virtual device list. It creates zero tasks and reports no credentials.

| Failed stage | What to check |
| --- | --- |
| `configuration` | Use the `api-url` and `api-token` files from the same running simulator. |
| `dependency` | Run the bridge with Python 3.12 and the installed MCP requirements. |
| `handshake` | Confirm that the same interpreter can start the bridge over stdio. |
| `discovery` | Check that the MCP client points to this release of `robot_agent.py`. |
| `simulator` | Check that the virtual guest is ready and the token belongs to that guest. |

The local test exercised successful discovery, missing configuration and dependencies, a failed handshake, mismatched tools, refusal by the guest, and a response timeout. It confirmed the original task queue and device state were unchanged. [Exact verification](MCP-DOCTOR-RESULTS.json) · [Reproduce the fixture](experiments/mcp-doctor-checks.py)

### Recover the result in Robot X

Studio's integrated workflow submits one MCP task, reads back the result from Ubuntu, and writes its UUID to the Robot X journal. A cold boot from the same disk verifies the saved result. [Instructions and recording](DEMONSTRATIONS.en.md#mcp-and-robot-x--recover-a-task-result)
