"""Carry one reviewed simulator skill result into a cold-recovered Robot X journal."""

import argparse
import asyncio
from importlib.util import find_spec
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import UUID

from boot_kernel import ROOT, boot, build, seed_state, sha256, source_identity

CAMERA_SKILL = {"name": "camera-640x480", "version": 1}


def verify_workflow(observed, reference):
    """Match the tested behavior without requiring identical UUIDs, disk bytes, or clocks."""
    actual = observed["workflow"]
    expected = reference["workflow"]
    for key in ("skill", "generation", "arguments", "camera_before", "readback"):
        if actual[key] != expected[key]:
            raise ValueError(f"Integrated workflow mismatch: {key}")
    task = actual["task"]
    if any(task[key] != expected["task"][key] for key in ("status", "response")):
        raise ValueError("Integrated workflow mismatch: API task result")
    identifier = actual["correlation_id"]
    if str(UUID(identifier)) != identifier or task["id"] != identifier:
        raise ValueError("Integrated workflow has inconsistent task IDs")
    if str(UUID(actual["snapshot_id"])) != actual["snapshot_id"]:
        raise ValueError("Integrated workflow is missing a snapshot ID")
    journal = actual["robot_x"]
    expected_journal = expected["robot_x"]
    expected_checkpoint = expected_journal["checkpoint"].replace(expected["correlation_id"], identifier)
    if (journal["recovery"] != expected_journal["recovery"]
            or journal["checkpoint"] != expected_checkpoint
            or not journal["checklist_line"].startswith("[x] ")
            or identifier not in journal["checklist_line"]):
        raise ValueError("Integrated workflow did not recover the matching task and checkpoint")
    hashes = journal["state_sha256"]
    if any(len(hashes[key]) != 64 or any(c not in "0123456789abcdef" for c in hashes[key])
           for key in ("before", "saved", "after_cold_read")):
        raise ValueError("Integrated workflow is missing a valid journal hash")
    if hashes["before"] == hashes["saved"] or hashes["saved"] != hashes["after_cold_read"]:
        raise ValueError("Integrated workflow did not read the saved disk unchanged")


def mcp_submit(run, request_id):
    command = [sys.executable, "-B", str(Path(__file__).resolve()), str(run), request_id]
    environment = None
    if find_spec("mcp") is None:
        command = ["uv", "run", "--no-project", "--python", "3.12", "--with-requirements",
                   str(ROOT / "requirements-mcp.txt"), "python", *command[1:]]
        environment = {**os.environ, "UV_CACHE_DIR": str(run / "uv-cache"), "UV_NO_PROGRESS": "1"}
    result = subprocess.run(command, cwd=ROOT, env=environment, check=True, capture_output=True,
                            text=True, timeout=160)
    return json.loads(result.stdout)


async def run_mcp(run, request_id):
    from mcp import Client, StdioServerParameters

    server = StdioServerParameters(command=sys.executable, args=[
        "-B", str(ROOT / "robot_agent.py"), "mcp", "serve",
        "--api-url-file", str(run / "api-url"), "--api-token-file", str(run / "api-token"),
    ], env={"PYTHONPATH": os.environ["PYTHONPATH"]} if "PYTHONPATH" in os.environ else None)

    async def tool(client, name, arguments):
        response = await client.call_tool(name, arguments)
        if response.is_error:
            raise RuntimeError(f"MCP {name} did not complete")
        return response.structured_content or json.loads(response.content[0].text)

    async with Client(server) as client:
        submitted = await tool(client, "submit_skill", {**CAMERA_SKILL, "request_id": request_id})
        if submitted["id"] != request_id:
            raise RuntimeError("MCP returned a different task ID")
        for _ in range(60):
            completed = await tool(client, "task_status", {"task_id": request_id})
            if completed["status"] == "succeeded":
                return {"snapshot_id": submitted["snapshot_id"], "generation": submitted["generation"],
                        "task": completed}
            if completed["status"] not in {"accepted", "running", "cancelling"}:
                break
            await asyncio.sleep(0.05)
    raise RuntimeError("The MCP task did not reach succeeded")


def record_and_recover(run, workflow, accel):
    staged = run / "rx"
    staged.mkdir()
    build_id, _ = source_identity()
    _, disk = build(staged, build_id)
    state = staged / "state.img"
    seed_state(state, ROOT / "BOOT_CHECKLIST.md")
    identifier = workflow["correlation_id"]
    mode = workflow["readback"]["camera"]["mode"]
    stopped = workflow["readback"]["stop_latched"]
    position = workflow["readback"]["position_m"]
    summary = f"camera={mode} stop={'latched' if stopped else 'clear'} x={position:g}m"
    checkpoint = f"MCP {identifier} {summary}"
    entries = (f"Camera workflow {identifier}", summary, checkpoint)
    initial = sha256(state)
    _, _, saved = boot(staged, disk, state, build_id, False, accel=accel, journal_entries=entries)
    persisted = sha256(state)
    cold = staged / "r"
    cold.mkdir()
    _, _, recovered = boot(cold, disk, state, build_id, False, restored=saved, accel=accel)
    after_read = sha256(state)
    if initial == persisted or persisted != after_read:
        raise RuntimeError("Robot X did not persist and read the same state disk")
    print(f"Guest state disk: {state}", flush=True)
    return {
        "accelerator": accel,
        "checkpoint": checkpoint,
        "checklist_line": saved["task_line"].strip(),
        "state_sha256": {"before": initial, "saved": persisted, "after_cold_read": after_read},
        "recovery": recovered,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("request_id")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(run_mcp(args.run, args.request_id))))
