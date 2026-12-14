"""Keep isolated Service Node addressing explicit and safe for existing projects."""

import json
from pathlib import Path
from subprocess import CalledProcessError, CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from service_node.manager import ComposeTimedOut, ServiceNode
from service_node.network import docker_network_settings, private_pool, verify_unused_pool


POOL = "10.233.227.0/26"


class ServiceNetworkTests(unittest.TestCase):
    def test_derived_ranges_are_four_disjoint_private_subnets(self):
        settings = docker_network_settings(private_pool(POOL))
        self.assertEqual(list(settings.values()), ["10.233.227.0/28", "10.233.227.16/28",
                                                   "10.233.227.32/28", "10.233.227.48/28"])
        for bad in ("10.233.227.1/26","10.233.227.0/27","2001:db8::/26","8.8.8.0/26","127.0.0.0/26",[]):
            with self.subTest(block=bad), self.assertRaisesRegex(ValueError,"serviceNodeNetworkInvalid"):
                private_pool(bad)

    def test_reads_host_and_docker_ranges_without_changing_them(self):
        def output(value):
            return CompletedProcess([], 0, stdout=json.dumps(value))
        pools=[{"IPAM":{"Config":[{"Subnet":"172.17.0.0/16"},{"Subnet":"fd15::/64"}]}}]
        routes=output([{"dst":"default"},{"dst":"192.168.2.0/24"}])
        ids=CompletedProcess([], 0, stdout="abcdef\n")
        with patch("service_node.network.subprocess.run", side_effect=[routes,ids,output(pools)]) as proc:
            verify_unused_pool(private_pool(POOL))
            self.assertEqual(proc.call_args_list[0].args[0], ["ip","-j","-4","route","show","table","all"])
            self.assertEqual(proc.call_args_list[2].args[0][-3:], ["network","inspect","abcdef"])
        pools[0]["IPAM"]["Config"].append({"Subnet":"10.233.227.32/28"})
        with patch("service_node.network.subprocess.run",side_effect=[routes,ids,output(pools)]):
            with self.assertRaisesRegex(ValueError,"serviceNodeNetworkOverlap"):
                verify_unused_pool(private_pool(POOL))

    def test_existing_state_cannot_switch_networks(self):
        with TemporaryDirectory() as tmp:
            node=ServiceNode(Path(tmp)/"node")
            with patch("service_node.manager.verify_unused_pool") as verified:
                config=node.initialize(39544,network_pool=POOL)
                self.assertEqual(node.initialize(39544),config)
                with self.assertRaisesRegex(ValueError,"serviceNodeNetworkFixed"):
                    node.initialize(39544,network_pool="10.233.227.64/26")
            verified.assert_called_once_with(private_pool(POOL))

    def test_only_custom_nodes_use_the_compose_overlay(self):
        with TemporaryDirectory() as tmp:
            node=ServiceNode(tmp)
            with patch("service_node.manager.subprocess.run", return_value=CompletedProcess([],0,stdout="ok")) as proc:
                node.compose({"task_port":39544,"project":"fixture"}, ["ps"], limit=10)
                self.assertNotIn("compose-network.yaml"," ".join(proc.call_args.args[0]))
                node.compose({"task_port":39544,"project":"fixture","network_pool":POOL}, ["ps"], limit=10)
                self.assertIn("compose-network.yaml"," ".join(proc.call_args.args[0]))
                self.assertEqual(proc.call_args.kwargs["env"]["ROBOT_SERVICE_MEMORY_CIDR"],"10.233.227.32/28")

    def test_names_address_pool_exhaustion_and_a_slow_memory_probe(self):
        node=ServiceNode("/fixture")
        failure=CalledProcessError(1,["docker"],stderr="all predefined address pools have been fully subnetted")
        with patch("service_node.manager.subprocess.run",side_effect=failure):
            with self.assertRaisesRegex(ValueError,"serviceNodeAddressPoolEmpty"):
                node.compose({"task_port":39544,"project":"fixture"}, ["up"], limit=10)
        with patch.object(node,"task_operation",return_value={"items":[]}), \
             patch.object(node,"compose",side_effect=ComposeTimedOut("memory readiness")) as docker:
            with self.assertRaisesRegex(ValueError,"serviceNodeMemoryCheckPending"):
                node.check_services({},memory_timeout=45)
            self.assertEqual(docker.call_args.kwargs["limit"],45)


if __name__ == "__main__":
    unittest.main()
