"""Move the test toplevel by a real compositor transaction."""
import json
import os
import socket
import struct
import sys


def request(method, data):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(4)
        sock.connect(os.environ["WAYFIRE_SOCKET"])
        payload = json.dumps({"method": "window-rules/" + method, "data": data}).encode()
        sock.sendall(struct.pack("=I", len(payload)) + payload)
        with sock.makefile("rb") as stream:
            length, = struct.unpack("=I", stream.read(4))
            return json.loads(stream.read(length))


views = request("list-views", {})
if len(sys.argv) == 1:
    for view in views:
        print(view["id"], view["app-id"], view["title"], view["geometry"])
else:
    view, = [v for v in views if v["title"] == "Backdrop calibration"]
    geometry = view["geometry"].copy()
    geometry.update(x=int(sys.argv[1]), y=int(sys.argv[2]))
    print(request("configure-view", {"id": view["id"], "geometry": geometry}))
