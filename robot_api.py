"""HTTP projection of the active device capabilities in the robot registry."""

from contextlib import contextmanager
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Thread
from urllib.parse import urlsplit

from robot_tasks import EMERGENCY_STOP, TaskCapacity, TaskConflict, identifier

ACTION_PATH = re.compile(r"/v1/devices/([a-z0-9-]+)/actions/([a-z0-9._]+)")
TASK_CANCEL_PATH = re.compile(r"/v1/tasks/([0-9a-fA-F-]{36})/cancel")
TASK_RETRY_PATH = re.compile(r"/v1/tasks/([0-9a-fA-F-]{36})/retry")
SNAPSHOT_ID_SCHEMA = {"type": "string", "format": "uuid"}


def action_path(device, operation):
    return f"/v1/devices/{device}/actions/{operation}"


def openapi(snapshot, has_tasks=False):
    paths = {
        "/v1/devices": {
            "get": {"summary": "Current device inventory", "responses": {"200": {"description": "Inventory"}}}
        },
        "/openapi.json": {
            "get": {"summary": "Current API contract", "responses": {"200": {"description": "OpenAPI document"}}}
        },
    }
    if has_tasks:
        paths["/v1/tasks"] = {"post": {
            "summary": "Submit one current adapter command and get a durable task ID",
            "description": "New tasks require a current snapshot_id except emergency stop. Replays retain their saved status.",
            "requestBody": {"required": True, "content": {"application/json": {"schema": {
                "type": "object", "additionalProperties": False,
                "required": ["request_id", "device_id", "generation", "operation", "arguments"],
                "properties": {
                    "request_id": {"type": "string", "format": "uuid"},
                    "device_id": {"type": "string"}, "generation": {"type": "integer"},
                    "operation": {"type": "string"}, "arguments": {"type": "object"},
                    "snapshot_id": SNAPSHOT_ID_SCHEMA,
                },
            }}}},
            "responses": {"202": {"description": "Durable task status"}, "409": {"description": "Submission ID reused"},
                          "429": {"description": "Task storage reached its configured limit"}},
        }}
        paths["/v1/tasks/{id}/cancel"] = {"post": {
            "summary": "Cancel an accepted task or request cooperative cancellation",
            "parameters": [{"name": "id", "in": "path", "required": True,
                            "schema": {"type": "string", "format": "uuid"}}],
            "responses": {"200": {"description": "Persisted task status"},
                          "404": {"description": "Unknown task"},
                          "409": {"description": "Emergency stop cannot be cancelled"}},
        }}
        paths["/v1/tasks/{id}/retry"] = {"post": {
            "summary": "Explicit fresh attempt for a reviewed interrupted simulator action",
            "description": ("The previous outcome is unknown. Supply a new UUID and current device "
                            "generation and snapshot. Reuse the new UUID for transport retries. "
                            "Movement, stop and reset operations are not eligible."),
            "parameters": [{"name": "id", "in": "path", "required": True,
                            "schema": {"type": "string", "format": "uuid"}}],
            "requestBody": {"required": True, "content": {"application/json": {"schema": {
                "type": "object", "additionalProperties": False,
                "required": ["request_id", "generation", "snapshot_id"],
                "properties": {"request_id": SNAPSHOT_ID_SCHEMA, "generation": {"type": "integer", "minimum": 1},
                               "snapshot_id": SNAPSHOT_ID_SCHEMA},
            }}}},
            "responses": {"202": {"description": "Durable new attempt status"},
                          "400": {"description": "Invalid request"},
                          "404": {"description": "Unknown original task"},
                          "409": {"description": "Task not eligible, old ID or submission conflict"},
                          "429": {"description": "Task storage reached its configured limit"}},
        }}
        paths["/v1/tasks/{id}"] = {"get": {
            "summary": "Read persisted task status and result",
            "description": "Eligible interrupted simulator tasks include retry inputs and an outcome_unknown flag.",
            "parameters": [{"name": "id", "in": "path", "required": True,
                            "schema": {"type": "string", "format": "uuid"}}],
            "responses": {"200": {"description": "Task status"}, "404": {"description": "Unknown task"}},
        }}
    for device in snapshot["devices"]:
        generation = device["generation"]
        for capability in device["capabilities"]:
            operation = capability["operation"]
            properties = capability["arguments"]
            schema = {
                "type": "object",
                "required": ["generation", "arguments"],
                "additionalProperties": False,
                "properties": {
                    "generation": {"type": "integer", "const": generation},
                    "arguments": {
                        "type": "object",
                        "properties": properties,
                        "required": list(properties),
                        "additionalProperties": False,
                    },
                },
            }
            if operation != EMERGENCY_STOP:
                schema["required"].append("snapshot_id")
                schema["properties"]["snapshot_id"] = SNAPSHOT_ID_SCHEMA
            paths[action_path(device["id"], operation)] = {
                "post": {
                    "operationId": f'{device["id"]}.{operation}',
                    "requestBody": {"required": True, "content": {"application/json": {"schema": schema}}},
                    "responses": {
                        "200": {"description": "Result from the adapter"},
                        "400": {"description": "Invalid command data"},
                        "401": {"description": "Missing or invalid credentials"},
                        "404": {"description": "Device or operation unavailable"},
                        "409": {"description": "Device generation or snapshot expired"},
                    },
                },
            }
    return {
        "openapi": "3.1.1",
        "info": {"title": "Robot Control API", "version": "0.1.0"},
        "x-device-revision": snapshot["revision"],
        "x-robot-profile": snapshot["profile"],
        "paths": paths,
        "components": {"securitySchemes": {"controlToken": {"type": "http", "scheme": "bearer"}}},
        "security": [{"controlToken": []}],
    }


@contextmanager
def serving(registry, token, failure_type, bind, tasks=None):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def send_json(self, status, body):
            payload = json.dumps(body, ensure_ascii=False, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            if status == 401:
                self.send_header("WWW-Authenticate", "Bearer")
            self.end_headers()
            self.wfile.write(payload)

        def authorized(self):
            authorization = self.headers.get("Authorization", "").encode()
            if hmac.compare_digest(authorization, b"Bearer " + token):
                return True
            self.send_json(401, {"error": "unauthorized"})
            return False

        def do_GET(self):
            if not self.authorized():
                return
            path = urlsplit(self.path).path
            if tasks and path.startswith("/v1/tasks/"):
                try:
                    task_id = identifier(path.removeprefix("/v1/tasks/"))
                    task = tasks.get(task_id)
                except ValueError:
                    task = None
                if task:
                    return self.send_json(200, task)
                return self.send_json(404, {"error": "unknown_task"})
            match path:
                case "/v1/devices":
                    self.send_json(200, registry.snapshot())
                case "/openapi.json":
                    self.send_json(200, openapi(registry.snapshot(issue_lease=False), tasks is not None))
                case _:
                    self.send_json(404, {"error": "unknown_path"})

        def do_POST(self):
            if not self.authorized():
                return
            path = urlsplit(self.path).path
            cancel = TASK_CANCEL_PATH.fullmatch(path) if tasks is not None else None
            if cancel:
                try:
                    if self.headers.get("Content-Length", "0") != "0" or self.headers.get("Transfer-Encoding"):
                        return self.send_json(400, {"error": "invalid_body"})
                    item = tasks.cancel(identifier(cancel[1]))
                except TaskConflict as error:
                    return self.send_json(409, {"error": str(error)})
                except ValueError:
                    item = None
                if item is None:
                    return self.send_json(404, {"error": "unknown_task"})
                return self.send_json(200, item)
            match = ACTION_PATH.fullmatch(path)
            submit = tasks is not None and path == "/v1/tasks"
            retry = TASK_RETRY_PATH.fullmatch(path) if tasks is not None else None
            if match is None and not submit and not retry:
                self.send_json(404, {"error": "unknown_path"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if self.headers.get_content_type() != "application/json" or not 0 < length <= 4096:
                    raise ValueError("unexpected content type or length")
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError("incomplete request body")
                body = json.loads(raw)
                if not isinstance(body, dict):
                    raise ValueError("unexpected request keys")
                if not submit and not retry:
                    required = {"generation", "arguments"}
                    if match[2] != EMERGENCY_STOP:
                        required.add("snapshot_id")
                    if body.keys() != required:
                        raise ValueError("unexpected request keys")
                    if "snapshot_id" in required:
                        body["snapshot_id"] = identifier(body["snapshot_id"])
            except (ValueError, OSError):
                self.send_json(400, {"error": "invalid_body"})
                return
            if submit or retry:
                try:
                    task = tasks.retry(identifier(retry[1]), body) if retry else tasks.submit(body)
                except TaskConflict as conflict:
                    reason = str(conflict)
                    if not retry or reason not in {"task_not_retryable", "retry_requires_new_id"}:
                        reason = "task_id_conflict"
                    return self.send_json(409, {"error": reason})
                except TaskCapacity:
                    return self.send_json(429, {"error": "task_capacity"})
                except ValueError:
                    return self.send_json(400, {"error": "invalid_task"})
                if task is None:
                    return self.send_json(404, {"error": "unknown_task"})
                return self.send_json(202, task)
            device, operation = match.groups()
            try:
                result = registry.invoke({"device_id": device, "operation": operation, **body})
            except failure_type as failure:
                error = str(failure)
                status = {
                    "device_unavailable": 404,
                    "unsupported_action": 404,
                    "stale_generation": 409,
                    "expired_snapshot": 409,
                    "emergency_stop_active": 409,
                    "outside_workspace": 409,
                }.get(error, 400)
                self.send_json(status, {"error": error, **failure.details})
                return
            self.send_json(200, {"result": result})

    with ThreadingHTTPServer(bind, Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()
