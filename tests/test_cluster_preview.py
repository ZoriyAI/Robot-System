from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from model_server.cluster_plan import evaluate
from model_server.cluster_store import store_package
from model_server.cluster_volume import create_image, verify_image
from model_server.common import GIB

ENGINE = "b13171-9dfd06783e12"
NOW = datetime(2026, 12, 12, tzinfo=timezone.utc)
DIGESTS = ["a" * 64, "b" * 64]


def node(name, gib, *, cached=(), engine=ENGINE, age=1, disk=90, state="idle"):
    return {"id":name, "state":state, "engine_build":engine,
            "ram_available_bytes":(gib - 1)*GIB, "engine_limit_bytes":gib*GIB*85//100,
            "disk_available_bytes":disk*GIB, "cached_sha256":list(cached),
            "observed_at":(NOW-timedelta(seconds=age)).isoformat()}


class PlacementTest(unittest.TestCase):
    def deployment(self):
        return {"id":"large-model","context":8192,"engine_build":ENGINE,"replicas":2,
                "blobs":[{"sha256":DIGESTS[0],"bytes":25*GIB},{"sha256":DIGESTS[1],"bytes":14*GIB}]}

    def test_prefers_verified_cache_rejects_stale_and_applies_gates_per_node(self):
        plan=evaluate(self.deployment(), [node("wide",64),node("warm",64,cached=DIGESTS),
                                          node("tight",32),node("stale",64,age=60),
                                          node("short-disk",64,disk=38),node("maintenance",64,state="draining"),
                                          node("wrong-engine",64,engine="b2-aaaaaaaaaaaa")],NOW)
        self.assertEqual(plan["selected_nodes"],["warm","wide"])
        self.assertEqual(plan["unplaced_replicas"],0)
        actual={row["node"]:row for row in plan["candidates"]}
        self.assertEqual(actual["warm"]["download_bytes"],0)
        self.assertEqual(actual["tight"]["reasons"],["ram"])
        self.assertEqual(actual["stale"]["reasons"],["heartbeat_outside_window"])
        self.assertEqual(actual["short-disk"]["reasons"],["disk"])
        self.assertEqual(actual["maintenance"]["reasons"],["node_draining"])
        self.assertEqual(actual["wrong-engine"]["reasons"],["engine_mismatch"])

    def test_split_files_use_total_weight_and_each_replica_needs_its_own_ram(self):
        plan=evaluate(self.deployment(),[node("one",32),node("two",32,cached=(DIGESTS[0],))],NOW)
        self.assertEqual(plan["weight_bytes"],39*GIB)
        self.assertEqual(plan["selected_nodes"],[])
        self.assertEqual(plan["unplaced_replicas"],2)
        self.assertEqual(plan["candidates"][0]["download_bytes"],14*GIB)

    def test_rejects_duplicate_node_reports(self):
        with self.assertRaisesRegex(ValueError,"Duplicate node"):
            evaluate(self.deployment(),[node("one",64),node("one",64)],NOW)


class StoreTest(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.source=self.root/"input"
        self.source.mkdir()
        self.server=self.root/"server"
        self.node=self.root/"node"
        self.data=[b"one-part"*4096,b"two-part"*4096]
        parts=[]
        for index,payload in enumerate(self.data,1):
            name=f"model-{index:05d}-of-00002.gguf"
            (self.source/name).write_bytes(payload)
            parts.append({"name":name,"sha256":sha256(payload).hexdigest(),"bytes":len(payload)})
        self.package={"id":"cluster-fixture","blobs":parts}

    def test_resumes_a_known_partial_and_reuses_verified_package_after_a_move(self):
        central=store_package(self.package,self.source,self.server,from_store=False)
        first=self.package["blobs"][0]
        pending=self.node/"blobs"/(first["sha256"]+".part")
        pending.parent.mkdir(parents=True)
        pending.write_bytes(self.data[0][:101])
        received=store_package(self.package,self.server,self.node,from_store=True)
        self.assertEqual(received["artifacts"][0]["resumed_bytes"],101)
        restored=store_package(self.package,self.node,self.root/"new-server",from_store=True)
        reused=store_package(self.package,self.root/"new-server",self.node,from_store=True)
        self.assertEqual(central["manifest_sha256"],restored["manifest_sha256"])
        self.assertEqual(received["manifest_sha256"],reused["manifest_sha256"])
        self.assertEqual([r["copied_bytes"] for r in reused["artifacts"]],[0,0])

    def test_damaged_split_keeps_the_package_unpublished_and_can_be_retried(self):
        store_package(self.package,self.source,self.server,from_store=False)
        second=self.package["blobs"][1]
        original=self.server/"blobs"/second["sha256"]
        original.chmod(0o600)
        original.write_bytes(b"x"*len(self.data[1]))
        with self.assertRaisesRegex(ValueError,"SHA-256"):
            store_package(self.package,self.server,self.node,from_store=True)
        self.assertFalse((self.node/"manifests").is_dir())
        self.assertEqual(len(list((self.node/"blobs").glob("*.failed-*"))),1)
        original.write_bytes(self.data[1])
        recovered=store_package(self.package,self.server,self.node,from_store=True)
        self.assertEqual(recovered["state"],"files_verified")
        self.assertEqual(recovered["artifacts"][0]["copied_bytes"],0)

    def test_rejects_link_and_fifo_sources_without_publishing_a_manifest(self):
        import os

        first=self.source/self.package["blobs"][0]["name"]
        kept=self.root/"original.gguf"
        first.replace(kept)
        first.symlink_to(kept)
        with self.assertRaises(OSError):
            store_package(self.package,self.source,self.server,from_store=False)
        first.rename(self.root/"rejected-link.gguf")
        os.mkfifo(first)
        with self.assertRaisesRegex(ValueError,"source file size"):
            store_package(self.package,self.source,self.server,from_store=False)
        self.assertFalse((self.server/"manifests").is_dir())

    def test_two_imports_share_the_same_verified_artifacts(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            def run():
                return store_package(self.package,self.source,self.server,from_store=False)
            first,second=[future.result() for future in (pool.submit(run),pool.submit(run))]
        self.assertEqual(first["manifest_sha256"],second["manifest_sha256"])
        self.assertEqual(sum(p["copied_bytes"] for r in (first,second) for p in r["artifacts"]),
                         sum(len(data) for data in self.data))

    def test_custom_image_reopens_and_rejects_corruption_and_truncation(self):
        store_package(self.package,self.source,self.server,from_store=False)
        target=self.root/"datastore.img"
        saved=create_image(target,self.package,self.server)
        self.assertEqual(verify_image(target),saved)
        with self.assertRaises(FileExistsError):
            create_image(target,self.package,self.server)
        corrupted=self.root/"changed.img"
        source=target.read_bytes()
        corrupted.write_bytes(source[:-1]+bytes([source[-1] ^ 0xff]))
        with self.assertRaisesRegex(ValueError,"failed its checksum"):
            verify_image(corrupted)
        corrupted.write_bytes(source[:-3])
        with self.assertRaisesRegex(ValueError,"ended early"):
            verify_image(corrupted)
        corrupted.write_bytes(bytes(4096)+source[4096:])
        with self.assertRaisesRegex(ValueError,"committed"):
            verify_image(corrupted)
