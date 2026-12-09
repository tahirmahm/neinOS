#!/usr/bin/env python3
"""Drive the fixed installation command in the private disposable recovery console."""
import argparse
from pathlib import Path
import socket
import time


def connect(path):
    until = time.monotonic() + 40
    while time.monotonic() < until:
        connection = socket.socket(socket.AF_UNIX)
        try:
            connection.connect(str(path))
            return connection
        except (FileNotFoundError, ConnectionRefusedError):
            connection.close()
            time.sleep(0.25)
    raise TimeoutError("Recovery serial socket did not become available")


def observe(connection, marker, seconds):
    connection.settimeout(1)
    until = time.monotonic() + seconds
    recent = b""
    while time.monotonic() < until:
        try:
            chunk = connection.recv(4096)
        except TimeoutError:
            continue
        if not chunk:
            break
        recent = recent[-256:] + chunk
        if marker in recent:
            return
    raise TimeoutError(f"Recovery console did not emit {marker!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", type=Path)
    options = parser.parse_args()
    with connect(options.socket) as connection:
        observe(connection, b"\n# ", 180)
        command = (
            "(test -r /proc/1/stat || mount -t proc proc /proc) "
            "&& (test -d /sys/devices || mount -t sysfs sysfs /sys) "
            "&& mount -o remount,rw / && mkdir -p /run/neinos-refresh "
            "&& modprobe iso9660 && mount -o ro,nosuid,nodev /dev/vdb /run/neinos-refresh "
            "&& /bin/sh /run/neinos-refresh/install.sh"
        )
        for char in command.encode() + b"\r":
            connection.sendall(bytes([char]))
            time.sleep(0.008)
        observe(connection, b"DELTA_RUNTIME_STAGE_PASS", 300)


if __name__ == "__main__":
    main()
