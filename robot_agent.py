"""Validate versioned robot skills and serve bounded MCP tools over stdio."""

import argparse
import asyncio
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
NAME = re.compile(r"[a-z][a-z0-9-]{0,62}")
ALLOWED = frozenset({"camera.status", "camera.set_mode", "drive.status", "drive.safety_status", "drive.plan_to"})
TOOL_NAMES = ("devices", "skills", "submit_skill", "task_status")


def validate_skill(document):
    expected = {"name", "version", "description", "device_id", "operation", "arguments"}
    if not isinstance(document, dict) or document.keys() != expected:
        raise ValueError("Expected name, version, description, device_id, operation and arguments")
    for field in ("name", "device_id"):
        if not isinstance(document[field], str) or not NAME.fullmatch(document[field]):
            raise ValueError(f"Invalid {field}")
    if type(document["version"]) is not int or not 1 <= document["version"] <= 9999:
        raise ValueError("Skill version must be an integer from 1 to 9999")
    description = document["description"]
    if not isinstance(description, str) or not 1 <= len(description) <= 300:
        raise ValueError("Enter a short description")
    op = document["operation"]
    if not isinstance(op, str) or op not in ALLOWED or not isinstance(document["arguments"], dict):
        raise ValueError("Choose an allowed simulated operation and its arguments")
    if len(json.dumps(document["arguments"], allow_nan=False).encode()) > 1024:
        raise ValueError("Skill arguments exceed the supported size")
    return document


def read_skill(path):
    if path.stat().st_size > 16_384 or not path.is_file() or path.is_symlink():
        raise ValueError("Expected a regular versioned JSON skill under 16 KB")
    skill = validate_skill(json.loads(path.read_bytes()))
    if path.name != filename(skill["name"], skill["version"]):
        raise ValueError("The skill name and version must match its filename")
    return skill


def filename(name, version):
    if not isinstance(name, str) or not NAME.fullmatch(name) or type(version) is not int or not 1 <= version <= 9999:
        raise ValueError("Invalid skill name or version")
    return f"{name}.r{version}.json"


def installed_skills(folder):
    return [read_skill(path) for path in sorted(folder.glob("*.r*.json"))]


def publish_skill(draft, folder):
    skill = validate_skill(draft)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    destination = folder / filename(skill["name"], skill["version"])
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as output:
            temporary = Path(output.name)
            json.dump(skill, output, ensure_ascii=False, indent=2, allow_nan=False)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        # Publish only a complete file, and never overwrite an immutable version.
        os.link(temporary, destination)
        descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        if temporary is not None:
            temporary.unlink()
    return destination


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class RobotClient:
    def __init__(self, address, token_path):
        uri = urlsplit(address)
        if uri.scheme != "http" or uri.netloc != f"127.0.0.1:{uri.port}" or uri.port is None or uri.path not in ("", "/") or uri.query or uri.fragment:
            raise ValueError("Use the simulated guest's exact http://127.0.0.1:PORT address")
        self.address = f"http://127.0.0.1:{uri.port}"
        self.token = token_path.read_text().strip()
        if len(self.token) < 32 or not self.token.isascii() or not self.token.isalnum():
            raise ValueError("The guest bearer token file is invalid")
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, path, body=None, *, method=None):
        headers = {"Authorization": "Bearer " + self.token}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body, allow_nan=False).encode()
        request = Request(self.address + path, data=data, headers=headers, method=method)
        with self.opener.open(request, timeout=8) as reply:
            return json.load(reply)


def queue_skill(api, skill, request_id):
    from robot_tasks import identifier

    snapshot = api.request("/v1/devices")
    if snapshot.get("profile") != "simulation":
        raise ValueError("Only the simulated robot profile is authorized")
    device = next((device for device in snapshot["devices"] if device["id"] == skill["device_id"]), None)
    if device is None or skill["operation"] not in {cap["operation"] for cap in device["capabilities"]}:
        raise ValueError("The selected skill is unavailable on the current device")
    receipt = api.request("/v1/tasks", {
        "request_id": identifier(request_id), "device_id": device["id"], "generation": device["generation"],
        "operation": skill["operation"], "arguments": skill["arguments"], "snapshot_id": snapshot["snapshot_id"],
    })
    return {**receipt, "snapshot_id": snapshot["snapshot_id"], "generation": device["generation"]}


def serve_mcp(api, folder):
    from mcp.server import MCPServer
    from robot_tasks import identifier

    server = MCPServer("Viewfinder Robot Simulation")

    @server.tool()
    def devices() -> dict:
        """List the current simulated devices and their available capabilities."""
        return api.request("/v1/devices")

    @server.tool()
    def skills() -> list[dict]:
        """List the reviewed skills installed on this machine."""
        return installed_skills(folder)

    @server.tool()
    def submit_skill(name: str, version: int, request_id: str) -> dict:
        """Submit a specific installed skill version and return the durable task ID."""
        skill = read_skill(folder / filename(name, version))
        return queue_skill(api, skill, request_id)

    @server.tool()
    def task_status(task_id: str) -> dict:
        """Read a submitted skill's status and saved response."""
        return api.request("/v1/tasks/" + identifier(task_id))

    server.run(transport="stdio")



async def diagnose_mcp(api_url_file, api_token_file, skills_dir):
    """Verify the actual bridge without submitting a task or printing keys."""
    checked = []
    report = {"checks_passed": checked, "python": ".".join(map(str, sys.version_info[:3]))}

    def failed(stage, advice):
        return {**report, "status": "failed", "stage": stage, "next_step": advice}

    try:
        RobotClient(api_url_file.read_text().strip(), api_token_file)
    except (OSError, ValueError):
        return failed("configuration", "Use api-url and api-token from the same running simulator.")
    checked.append("configuration")
    try:
        from mcp import Client, MCPError, StdioServerParameters
        report["mcp"] = version("mcp")
    except ImportError:
        return failed("dependency", "Run with Python 3.12 and the project's requirements-mcp.txt.")
    checked.append("dependency")

    server = StdioServerParameters(command=sys.executable, args=[
        "-B", str(Path(__file__).resolve()), "mcp", "serve",
        "--api-url-file", str(api_url_file), "--api-token-file", str(api_token_file),
        "--skills-dir", str(skills_dir),
    ], env={"PYTHONPATH": os.environ["PYTHONPATH"]} if "PYTHONPATH" in os.environ else None)
    stage = "handshake"
    advice = {
        "handshake": "Check that the same Python can start robot_agent.py mcp serve.",
        "discovery": "Check that the client is running this release of robot_agent.py.",
        "simulator": "Check that the simulated guest is ready and the two files come from that run.",
    }
    try:
        async with asyncio.timeout(25):
            async with Client(server, read_timeout_seconds=10) as client:
                checked.append(stage)
                stage = "discovery"
                tools = (await client.list_tools()).tools
                if sorted(tool.name for tool in tools) != sorted(TOOL_NAMES) or any(
                    tool.input_schema.get("type") != "object" for tool in tools
                ):
                    return failed(stage, advice[stage])
                report["tools"] = sorted(tool.name for tool in tools)
                checked.append(stage)
                stage = "simulator"
                result = await client.call_tool("devices", {})
                if result.is_error:
                    return failed(stage, advice[stage])
                devices = result.structured_content or json.loads(result.content[0].text)
                if devices.get("profile") != "simulation" or not isinstance(devices.get("devices"), list):
                    return failed(stage, advice[stage])
                report["device_count"] = len(devices["devices"])
                checked.append(stage)
    except (MCPError, TimeoutError, OSError, ValueError, RuntimeError, TypeError, AttributeError, IndexError, ExceptionGroup):
        return failed(stage, advice[stage])
    return {**report, "status": "ready"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sections = parser.add_subparsers(dest="section", required=True)
    skill = sections.add_parser("skill").add_subparsers(dest="operation", required=True)
    check = skill.add_parser("check")
    check.add_argument("path", type=Path)
    create = skill.add_parser("create", help="Publish a reviewed draft as a new local version")
    create.add_argument("draft", type=Path)
    create.add_argument("--skills-dir", type=Path, required=True)
    mcp = sections.add_parser("mcp").add_subparsers(dest="operation", required=True)
    mcp.add_parser("tools")
    serve = mcp.add_parser("serve")
    doctor = mcp.add_parser("doctor", help="Check the stdio bridge and read the simulator device list")
    for operation in (serve, doctor):
        operation.add_argument("--api-url-file", type=Path, required=True)
        operation.add_argument("--api-token-file", type=Path, required=True)
        operation.add_argument("--skills-dir", type=Path, default=ROOT / "skills")
    args = parser.parse_args()
    try:
        if args.operation == "check":
            print(json.dumps(read_skill(args.path), ensure_ascii=False))
        elif args.operation == "create":
            draft = json.loads(args.draft.read_text(encoding="utf-8"))
            print(publish_skill(draft, args.skills_dir))
        elif args.operation == "tools":
            print("\n".join(TOOL_NAMES))
        elif args.operation == "doctor":
            report = asyncio.run(diagnose_mcp(args.api_url_file, args.api_token_file, args.skills_dir))
            print(json.dumps(report, ensure_ascii=False))
            if report["status"] != "ready":
                parser.exit(1)
        else:
            serve_mcp(RobotClient(args.api_url_file.read_text().strip(), args.api_token_file), args.skills_dir)
    except (OSError, ValueError, ImportError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
