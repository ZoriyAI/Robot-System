from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from model_server.cluster_center import reserve
from model_server.cluster_deploy import deploy
from model_server.cluster_store import manifest_digest, store_package
from model_server.common import GIB

ENGINE = "b13171-0123456789ab"
SETTINGS = {"context": 8192, "kv_cache": "f16", "threads": 4, "prompt_threads": 6,
            "repack": "off", "decoding": "standard"}


class Node:
    def __init__(self):
        self.events = []
        self.models = []
        self.active = None
        self.engine = ENGINE
        self.ram = {"available": 31 * GIB, "budget": 27 * GIB, "cap": 27 * GIB, "fit": "ready"}

    def request(self, route, body=None):
        if route == "/manage/status":
            return {"active": self.active, "models": self.models, "switching": False,
                    "profile_comparison": {"build": self.engine}, "job": {"state": "done"},
                    "engine_memory": {"swap_bytes": 0}, "memory": {"MemTotal": 32 * GIB}}
        if route == "/manage/import/inspect":
            return {"variants": [{"disk": {"available": 40 * GIB, "fits": True},
                                  "ram": self.ram}]}
        if route == "/manage/activate":
            self.events.append("activate")
            self.active = body
            return {"accepted": True}
        raise AssertionError(route)

    def upload(self, ident, path, part, renew):
        self.events.append("upload")
        renew()
        assert sha256(path.read_bytes()).hexdigest() == part["sha256"]
        self.models.append({"id": ident, "files": [part]})
        return part["bytes"]


class ClusterDeploymentTests(unittest.TestCase):
    def setUp(self):
        lab = TemporaryDirectory()
        self.addCleanup(lab.cleanup)
        path = Path(lab.name)
        source = path / "local-model-blob"
        payload = b"GGUF fixture for cluster deployment"
        source.write_bytes(payload)
        self.part = {"name": "sample.gguf", "bytes": len(payload), "sha256": sha256(payload).hexdigest()}
        self.store = path / "main"
        store_package({"id": "sample", "blobs": [self.part]}, source, self.store, from_store=False)
        self.ready, = (self.store / "manifests").glob("*.json")
        self.registry = path / "main.sqlite3"
        self.node = Node()

    def deploy(self, operation):
        return deploy(self.store, self.ready, self.registry, operation, self.node, "node-a", ENGINE, SETTINGS)

    def reserve_on_empty_node(self, operation, timestamp):
        return reserve(self.registry, operation, {"id": "sample", "blobs": [self.part],
                       "engine_build": ENGINE, **SETTINGS},
                       [{"id": "node-a", "state": "idle", "disk_available_bytes": 40 * GIB,
                         "ram_available_bytes": 31 * GIB, "engine_limit_bytes": 27 * GIB,
                         "observed_at": timestamp.isoformat(), "engine_build": ENGINE, "cached_sha256": []}],
                       timestamp)

    def test_deploys_from_main_then_reuses_only_the_matching_installed_package(self):
        first = self.deploy("deploy-one")
        self.assertEqual(self.node.events, ["upload", "activate"])
        self.assertEqual(first["transferred_bytes"], self.part["bytes"])
        second = self.deploy("deploy-two")
        self.assertEqual(self.node.events, ["upload", "activate", "activate"])
        self.assertEqual(second["transferred_bytes"], 0)
        self.assertEqual(first["deployment_sha256"], second["deployment_sha256"])
        with sqlite3.connect(self.registry) as db:
            self.assertEqual(db.execute("SELECT state FROM reservation ORDER BY rowid").fetchall(),
                             [("released",), ("released",)])

    def test_engine_mismatch_leaves_node_untouched(self):
        self.node.engine = "b13171-aaaaaaaaaaaa"
        with self.assertRaisesRegex(RuntimeError, "engine_mismatch"):
            self.deploy("wrong-engine")
        self.assertEqual(self.node.events, [])

    def test_engine_mismatch_blocks_reuse_of_an_existing_reservation(self):
        self.reserve_on_empty_node("held-lease", datetime.now(timezone.utc))
        self.node.engine = "b13171-aaaaaaaaaaaa"
        with self.assertRaisesRegex(RuntimeError, "engine_mismatch"):
            self.deploy("held-lease")
        self.assertEqual(self.node.events, [])

    def test_interrupted_upload_can_reuse_its_reservation_after_discovering_layout(self):
        self.reserve_on_empty_node("resume-upload", datetime.now(timezone.utc))
        self.node.models = [{"id": "sample", "files": [self.part],
                             "kv_layout": {"architecture": "qwen3", "layers": 40, "heads": 8,
                                           "key_length": 128, "value_length": 128}}]
        result = self.deploy("resume-upload")
        self.assertEqual(result["transferred_bytes"], 0)
        self.assertEqual(self.node.events, ["activate"])

    def test_replayed_lease_is_renewed_before_upload(self):
        started = datetime.now(timezone.utc) - timedelta(seconds=290)
        lease, = self.reserve_on_empty_node("resume-near-expiry", started)["reservations"]
        original_upload = self.node.upload

        def check_lease(*args):
            with sqlite3.connect(self.registry) as db:
                expires, = db.execute("SELECT expires_ms FROM reservation WHERE id=?", (lease["id"],)).fetchone()
            self.assertGreater(expires, lease["expires_unix_ms"] + 280_000)
            return original_upload(*args)

        self.node.upload = check_lease
        self.deploy("resume-near-expiry")
        self.assertEqual(self.node.events, ["upload", "activate"])

    def test_a_failed_initial_renewal_leaves_the_node_untouched(self):
        with patch("model_server.cluster_deploy.refresh_reservation",
                   side_effect=RuntimeError("The deployment lost its reservation.")):
            with self.assertRaisesRegex(RuntimeError, "lost its reservation"):
                self.deploy("renewal-lost")
        self.assertEqual(self.node.events, [])

    def test_active_model_allows_a_post_drain_ram_recheck(self):
        part = {**self.part, "bytes": 15 * GIB}
        package = {"id": "sample", "blobs": [part]}
        self.ready = self.store / "manifests" / "sample-ready.json"
        self.ready.write_text(json.dumps({**package, "manifest_sha256": manifest_digest(package)}))
        self.node.models = [{"id": "sample", "files": [part]}]
        self.node.ram.update(available=20 * GIB, budget=18 * GIB, fit="recheck")
        with self.assertRaisesRegex(RuntimeError, "lacks the RAM"):
            self.deploy("no-engine-to-drain")
        self.node.active = {"id": "sample", **SETTINGS}
        receipt = self.deploy("cached-with-active-engine")
        self.assertGreater(receipt["estimate_bytes"], 18 * GIB)
        self.assertEqual(receipt["transferred_bytes"], 0)
        self.assertEqual(self.node.events, ["activate"])

    def test_mismatched_cache_is_rejected_before_any_action(self):
        self.node.models = [{"id": "sample", "files": [{**self.part, "sha256": "a" * 64}]}]
        with self.assertRaisesRegex(RuntimeError, "different bytes"):
            self.deploy("wrong-file")
        self.assertEqual(self.node.events, [])

    def test_cached_qwen_layout_is_used_for_a_large_context(self):
        part = {**self.part, "bytes": 9 * GIB}
        package = {"id": "cached-qwen", "blobs": [part]}
        ready = self.store / "manifests" / "cached-qwen.json"
        ready.write_text(json.dumps({**package, "manifest_sha256": manifest_digest(package)}))
        self.node.models = [{"id": package["id"], "files": [part],
                             "kv_layout": {"architecture": "qwen3", "layers": 40, "heads": 8,
                                           "key_length": 128, "value_length": 128}}]
        result = deploy(self.store, ready, self.registry, "cached-context", self.node, "node-a", ENGINE,
                        {**SETTINGS, "context": 32768, "kv_cache": "q8_0"})
        self.assertEqual(result["transferred_bytes"], 0)
        self.assertLess(result["estimate_bytes"], 27 * GIB)
        self.assertEqual(self.node.events, ["activate"])
