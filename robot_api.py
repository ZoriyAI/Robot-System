"""HTTP projection of the active device capabilities in the robot registry."""

from contextlib import contextmanager
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Thread
from urllib.parse import urlsplit


ACTION_PATH = re.compile(r"/v1/devices/([a-z0-9-]+)/actions/([a-z0-9._]+)")


def action_path(device, operation):
    return f"/v1/devices/{device}/actions/{operation}"


def openapi(snapshot):
    paths = {
        "/v1/devices": {
            "get": {"summary": "Current device inventory", "responses": {"200": {"description": "Inventory"}}}
        },
        "/openapi.json": {
            "get": {"summary": "Current API contract", "responses": {"200": {"description": "OpenAPI document"}}}
        },
    }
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
def serving(registry, token, failure_type, bind):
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
            match urlsplit(self.path).path:
                case "/v1/devices":
                    self.send_json(200, registry.snapshot())
                case "/openapi.json":
                    self.send_json(200, openapi(registry.snapshot()))
                case _:
                    self.send_json(404, {"error": "unknown_path"})

        def do_POST(self):
            if not self.authorized():
                return
            match = ACTION_PATH.fullmatch(urlsplit(self.path).path)
            if match is None:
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
                if not isinstance(body, dict) or body.keys() != {"generation", "arguments"}:
                    raise ValueError("unexpected request keys")
            except (ValueError, OSError):
                self.send_json(400, {"error": "invalid_body"})
                return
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
                }.get(error, 400)
                self.send_json(status, {"error": error})
                return
            self.send_json(200, {"result": result})

    with ThreadingHTTPServer(bind, Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join()
