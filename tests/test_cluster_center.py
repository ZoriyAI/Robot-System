from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from model_server.cluster_center import reserve, snapshot_registry
from test_cluster_preview import DIGESTS, ENGINE, NOW, node


class ClusterCenterTest(unittest.TestCase):
    def setUp(self):
        scratch=TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.registry=Path(scratch.name)/"registry.sqlite3"
        self.deployment={"id":"provisional","context":8192,"engine_build":ENGINE,"replicas":1,
                         "blobs":[{"sha256":DIGESTS[0],"bytes":2*1024**3}]}
        self.nodes=[node("workstation",64)]

    def test_competing_operations_give_the_only_node_one_reservation_and_replay_is_stable(self):
        with ThreadPoolExecutor(max_workers=2) as tasks:
            requests=[tasks.submit(reserve,self.registry,f"job-{i}",self.deployment,self.nodes,NOW) for i in range(2)]
            results=[request.result() for request in requests]
        self.assertEqual(sorted(len(result["reservations"]) for result in results),[0,1])
        won=next(result for result in results if result["reservations"])
        self.assertEqual(reserve(self.registry,won["operation"],self.deployment,self.nodes,NOW),won)
        with self.assertRaisesRegex(ValueError,"different deployment"):
            reserve(self.registry,won["operation"],{**self.deployment,"context":4096},self.nodes,NOW)

    def test_expiration_preserves_the_old_id_and_allows_a_new_operation(self):
        won=reserve(self.registry,"initial",self.deployment,self.nodes,NOW)
        self.assertEqual(won["reservations"][0]["state"],"held")
        later=NOW+timedelta(minutes=6)
        nodes=[{**self.nodes[0],"observed_at":later.isoformat()}]
        again=reserve(self.registry,"initial",self.deployment,nodes,later)
        self.assertEqual(again["reservations"][0]["state"],"expired")
        next_operation=reserve(self.registry,"try-again",self.deployment,nodes,later)
        self.assertEqual(next_operation["reservations"][0]["state"],"held")
        self.assertNotEqual(again["reservations"][0]["id"],next_operation["reservations"][0]["id"])

    def test_backup_reopens_and_leaves_the_existing_backup_untouched(self):
        original=reserve(self.registry,"first",self.deployment,self.nodes,NOW)
        snapshot=self.registry.with_name("snapshot.sqlite3")
        snapshot_registry(self.registry,snapshot)
        with sqlite3.connect(snapshot) as restored:
            item=restored.execute("SELECT id,node_id,state FROM reservation").fetchone()
        self.assertEqual(item,(original["reservations"][0]["id"],"workstation","held"))
        before=snapshot.read_bytes()
        with self.assertRaises(FileExistsError):
            snapshot_registry(self.registry,snapshot)
        self.assertEqual(snapshot.read_bytes(),before)
