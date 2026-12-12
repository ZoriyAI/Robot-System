from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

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

    def request(self, route, body=None):
        if route == "/manage/status":
            return {"active": self.active, "models": self.models, "switching": False,
                    "profile_comparison": {"build": self.engine}, "job": {"state": "done"},
                    "engine_memory": {"swap_bytes": 0}}
        if route == "/manage/import/inspect":
            return {"variants": [{"disk": {"available": 40 * GIB, "fits": True},
                                  "ram": {"available": 31 * GIB, "budget": 27 * GIB, "fit": "ready"}}]}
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
