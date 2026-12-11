"""Address a QEMU control socket even from a deeply nested extraction."""

import os


def connect_local_socket(sock, path):
    # Linux checks the supplied address length before resolving the directory.
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        sock.connect(f"/proc/self/fd/{directory}/{path.name}")
    finally:
        os.close(directory)
