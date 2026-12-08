#!/usr/bin/env python3
"""Capture guest pixels or send explicit input over the private local QMP socket."""

import argparse
import json
from pathlib import Path
import socket


def execute(connection, command, arguments=None):
    request = {"execute": command}
    if arguments is not None:
        request["arguments"] = arguments
    connection.write(json.dumps(request).encode() + b"\n")
    connection.flush()
    while line := connection.readline():
        response = json.loads(line)
        if "error" in response:
            raise RuntimeError(response["error"])
        if "return" in response:
            return response["return"]
    raise RuntimeError("QMP closed before sending a response")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    capture = actions.add_parser("capture")
    capture.add_argument("output", type=Path)
    keys = actions.add_parser("keys")
    keys.add_argument("key", nargs="+")
    actions.add_parser("quit")
    options = parser.parse_args()
    with socket.socket(socket.AF_UNIX) as monitor:
        monitor.settimeout(15)
        monitor.connect(str(options.socket))
        with monitor.makefile("rwb") as connection:
            greeting = json.loads(connection.readline())
            if "QMP" not in greeting:
                raise RuntimeError("QMP greeting missing")
            execute(connection, "qmp_capabilities")
            if options.action == "capture":
                execute(connection, "screendump", {"filename": str(options.output.resolve())})
            elif options.action == "keys":
                execute(connection, "send-key", {
                    "keys": [{"type": "qcode", "data": key} for key in options.key],
                })
            else:
                execute(connection, "quit")


if __name__ == "__main__":
    main()
