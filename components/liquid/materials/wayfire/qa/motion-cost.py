"""Bounded compositor move + grim frame-readback cost; run inside the calibration guest."""
import json
from pathlib import Path
import socket
import statistics
import struct
import subprocess
import time
import os


def call(method, args):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(8)
        sock.connect(os.environ["WAYFIRE_SOCKET"])
        message = json.dumps({"method": method, "data": args}).encode()
        sock.sendall(struct.pack("=I", len(message)) + message)
        with sock.makefile("rb") as stream:
            length, = struct.unpack("=I", stream.read(4))
            value = json.loads(stream.read(length))
        if isinstance(value, dict) and "error" in value:
            raise RuntimeError(value)
        return value


def pss():
    with socket.socket(socket.AF_UNIX) as sock:
        sock.connect(os.environ["WAYFIRE_SOCKET"])
        pid, _, _ = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    line, = [l for l in Path(f"/proc/{pid}/smaps_rollup").read_text().splitlines() if l.startswith("Pss:")]
    return int(line.split()[1])


plugins = call("wayfire/get-config-option", {"option": "core/plugins"})["value"]
view, = [v for v in call("window-rules/list-views", {}) if v["title"] == "Backdrop calibration"]
geometry = {"x": 340, "y": 240, "width": 760, "height": 420}
results = {}
try:
    for mode in ("alpha", "frost", "refract"):
        selected = plugins if mode != "alpha" else " ".join(p for p in plugins.split() if p != "blur")
        call("wayfire/set-config-options", {"core/plugins": selected, "neinos-optics/refraction": mode == "refract"})
        time.sleep(0.5)
        elapsed = []
        for i in range(7):
            geometry["x"] = 340 + 17 * (i % 2)
            before = time.monotonic_ns()
            call("window-rules/configure-view", {"id": view["id"], "geometry": geometry})
            subprocess.run(["grim", "-t", "ppm", "/dev/null"], check=True, timeout=10)
            elapsed.append(round((time.monotonic_ns() - before) / 1e6, 2))
        results[mode] = {"warmup_ms": elapsed[0], "samples_ms": elapsed[1:],
                         "median_ms": statistics.median(elapsed[1:]), "compositor_pss_kib": pss()}
finally:
    call("wayfire/set-config-options", {"core/plugins": plugins, "neinos-optics/refraction": False})
print(json.dumps(results))
