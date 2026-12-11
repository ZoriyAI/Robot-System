import http.client
import json
from threading import Event, Thread
from unittest import TestCase

from robot_api import action_path, serving
from robot_runtime import Camera, Drive, Registry, Rejected


class RobotApiTest(TestCase):
    def setUp(self):
        self.now = 0
        self.registry = Registry(lambda: self.now)
        self.registry.attach("front-camera", Camera())
        self.registry.attach("drive", Drive())
        self.port = self.enterContext(serving(self.registry, b"test-token", Rejected, ("127.0.0.1", 0)))
        self.snapshot_id = self.snapshot()["snapshot_id"]

    def request(self, method, path, body=None, token=True, content_type="application/json"):
        with_client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=4)
        try:
            headers = {"Content-Type": content_type}
            if token:
                headers["Authorization"] = "Bearer test-token"
            with_client.request(method, path, body=body, headers=headers)
            response = with_client.getresponse()
            return response.status, json.load(response)
        finally:
            with_client.close()

    def snapshot(self):
        return self.request("GET", "/v1/devices")[1]

    def invoke(self, device, operation, generation, arguments, snapshot_id=None):
        payload = {"generation": generation, "arguments": arguments}
        if operation != "drive.emergency_stop":
            payload["snapshot_id"] = snapshot_id or self.snapshot_id
        body = json.dumps(payload)
        return self.request("POST", action_path(device, operation), body)

    def test_openapi_tracks_device_generation(self):
        route = action_path("front-camera", "camera.set_mode")
        initial = self.request("GET", "/openapi.json")[1]
        generation = initial["paths"][route]["post"]["requestBody"]["content"]["application/json"]["schema"]
        self.assertEqual(generation["properties"]["generation"]["const"], 1)
        self.assertEqual(self.invoke("front-camera", "camera.set_mode", 1, {"mode": "640x480"}),
                         (200, {"result": {"mode": "640x480"}}))
        self.assertEqual(self.invoke("front-camera", "camera.set_mode", 1, {"mode": "unsupported"})[0], 400)
        self.registry.detach("front-camera")
        self.assertEqual(self.invoke("front-camera", "camera.set_mode", 1, {"mode": "640x480"})[0], 404)
        self.assertNotIn(route, self.request("GET", "/openapi.json")[1]["paths"])
        self.registry.attach("front-camera", Camera())
        self.snapshot_id = self.snapshot()["snapshot_id"]
        self.assertEqual(self.invoke("front-camera", "camera.set_mode", 1, {"mode": "640x480"}),
                         (409, {"error": "stale_generation"}))

    def test_auth_json_limits_and_snapshot_expiry(self):
        self.assertEqual(self.request("GET", "/v1/devices", token=False)[0], 401)
        route = action_path("drive", "drive.move")
        for body in ("{", "[]", " " * 4097, '{"generation":2}'):
            with self.subTest(length=len(body), prefix=body[:16]):
                self.assertEqual(self.request("POST", route, body), (400, {"error": "invalid_body"}))
        self.now = 44
        other = self.snapshot()["snapshot_id"]
        self.assertNotEqual(self.snapshot_id, other)
        self.now = 45
        self.assertEqual(self.invoke("drive", "drive.move", 2, {"distance_m": 0.5}),
                         (409, {"error": "expired_snapshot"}))
        self.assertEqual(self.invoke("drive", "drive.emergency_stop", 2, {}),
                         (200, {"result": {"stopped": True}}))
        self.snapshot_id = other
        self.assertEqual(self.invoke("drive", "drive.move", 2, {"distance_m": 0.5}),
                         (409, {"error": "emergency_stop_active"}))
        self.assertEqual(self.invoke("drive", "drive.status", 2, {}), (200, {"result": {"position_m": 0.0}}))

    def test_current_direct_http_repeat_is_not_the_durable_task_endpoint(self):
        # Characterize the known P1-02 gap so its behavior cannot be mistaken for a deduplicated task.
        self.request("GET", "/v1/devices")
        for position in (0.5, 1.0):
            self.assertEqual(self.invoke("drive", "drive.move", 2, {"distance_m": 0.5}),
                             (200, {"result": {"position_m": position}}))

    def test_inventory_and_emergency_stop_are_available_during_a_slow_adapter_call(self):
        entered, release = Event(), Event()
        result = []

        class SlowCamera(Camera):
            def invoke(self, operation, args):
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("camera was not released by test")
                return super().invoke(operation, args)

        self.registry.attach("front-camera", SlowCamera())
        self.snapshot_id = self.snapshot()["snapshot_id"]
        worker = Thread(target=lambda: result.append(self.invoke("front-camera", "camera.status", 3, {})))
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(len(self.snapshot()["devices"]), 2)
            with self.registry.devices["drive"].serial:
                self.assertEqual(self.invoke("drive", "drive.emergency_stop", 2, {}),
                                 (200, {"result": {"stopped": True}}))
        finally:
            release.set()
            worker.join(5)
        self.assertEqual(result, [(200, {"result": {"mode": "320x240"}})])

    def test_absolute_workspace_rejection_preserves_position(self):
        self.assertEqual(self.snapshot()["devices"][0]["workspace"], {"min": 0.0, "max": 8.0})
        for index in range(1, 17):
            self.assertEqual(self.invoke("drive", "drive.move", 2, {"distance_m": 0.5}),
                             (200, {"result": {"position_m": index * 0.5}}))
        self.assertEqual(self.invoke("drive", "drive.move", 2, {"distance_m": 0.25}),
                         (409, {"error": "outside_workspace", "position_m": 8.0,
                                "workspace": {"min": 0.0, "max": 8.0}}))
        self.assertEqual(self.invoke("drive", "drive.status", 2, {}), (200, {"result": {"position_m": 8.0}}))
