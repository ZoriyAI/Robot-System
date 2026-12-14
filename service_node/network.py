"""Validate a private Compose address range before creating a Service Node."""

from ipaddress import IPv4Network, ip_network
import json
import subprocess


DOCKER = ("docker", "--host", "unix:///var/run/docker.sock")
PRIVATE_RANGES = tuple(IPv4Network(item) for item in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
NETWORK_NAMES = ("queue", "downloads", "memory", "team-readers")

OPERATOR_MESSAGES = {
    "serviceNodeNetworkInvalid": "Enter the network address of an unused private IPv4 /26 range.",
    "serviceNodeNetworkOverlap": "That range overlaps an existing Docker network or a route on this Ubuntu machine.",
    "serviceNodeNetworkInspect": "Studio could not read Docker networks and IPv4 routes. Check Docker access and iproute2.",
    "serviceNodeNetworkFixed": "Use a separate Service Node state directory to initialize another network range.",
    "serviceNodeAddressPoolEmpty": "Docker has no free default subnets. Use a separate Service Node state with an unused private IPv4 /26.",
    "serviceNodeMemoryCheckPending": "The task queue responded. Check services again while Basic Memory finishes starting.",
}


def private_pool(value):
    try:
        if not isinstance(value, str) or not 1 <= len(value) <= 18:
            raise ValueError
        network = IPv4Network(value)
        if network.prefixlen != 26 or not any(network.subnet_of(block) for block in PRIVATE_RANGES):
            raise ValueError
        return network
    except ValueError:
        raise ValueError("serviceNodeNetworkInvalid") from None


def docker_network_settings(pool):
    return {f"ROBOT_SERVICE_{name.upper().replace('-', '_')}_CIDR":str(subnet)
            for name, subnet in zip(NETWORK_NAMES, pool.subnets(new_prefix=28), strict=True)}


def read_network_list(command):
    result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=12)
    value = json.loads(result.stdout)
    if not isinstance(value, list) or not all(isinstance(entry, dict) for entry in value):
        raise ValueError
    return value


def verify_unused_pool(pool):
    try:
        routes = read_network_list(["ip", "-j", "-4", "route", "show", "table", "all"])
        observed = [IPv4Network(row["dst"], strict=False) for row in routes if row.get("dst") not in (None, "default")]
        docker = subprocess.run([*DOCKER, "network", "ls", "-q"], capture_output=True, text=True, check=True, timeout=12)
        ids = docker.stdout.split()
        if ids:
            networks = read_network_list([*DOCKER, "network", "inspect", *ids])
            if len(networks) != len(ids):
                raise ValueError
            for row in networks:
                configs = row["IPAM"]["Config"]
                for config in configs or ():
                    if config and config.get("Subnet"):
                        network = ip_network(config["Subnet"], strict=True)
                        if network.version == 4:
                            observed.append(network)
    except (KeyError, OSError, TypeError, ValueError, subprocess.SubprocessError):
        raise ValueError("serviceNodeNetworkInspect") from None
    if any(pool.overlaps(network) for network in observed):
        raise ValueError("serviceNodeNetworkOverlap")


def address_pool_exhausted(output):
    return any(detail in output.lower() for detail in (
        "all predefined address pools have been fully subnetted",
        "could not find an available, non-overlapping ipv4 address pool among the defaults",
    ))
