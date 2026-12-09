"""Small adapter to the Wayfire 0.9 ipc and ipc-rules plugins."""
import contextlib
import json
import os
from pathlib import Path
import queue
import socket
import struct
import subprocess
import threading
import time

from wayfire_identity import mapped_refraction, verified_refraction

from wayfire_session import record_startup

CONTROL = "org.neinos.ControlCentre"
SEARCH = "org.neinos.Searchlight"
FILES = {"thunar", "org.xfce.Thunar"}
EVENTS = ["view-mapped", "view-unmapped", "view-set-output", "view-geometry-changed", "view-app-id-changed"]
HEADER = struct.Struct("=I")
MAX_MESSAGE = 2 * 1024 * 1024


def peer_pid(channel):
    credentials = channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
    pid, uid, _gid = struct.unpack("3i", credentials)
    if uid != os.getuid() or not Path(f"/proc/{pid}/exe").samefile("/usr/bin/wayfire"):
        raise PermissionError("The socket peer is not this user's Wayfire compositor")
    return pid


@contextlib.contextmanager
def connection(socket_path=None, timeout=.6):
    with socket.socket(socket.AF_UNIX) as channel:
        channel.settimeout(timeout)
        channel.connect(os.environ["WAYFIRE_SOCKET"] if socket_path is None else str(socket_path))
        peer_pid(channel)
        with channel.makefile("rb") as reader:
            yield channel, reader


def read_message(reader):
    header = reader.read(HEADER.size)
    if len(header) != HEADER.size:
        raise EOFError("Wayfire closed its IPC connection")
    size, = HEADER.unpack(header)
    if not 0 < size <= MAX_MESSAGE:
        raise ValueError(f"Unexpected Wayfire message size {size}")
    body = reader.read(size)
    if len(body) != size:
        raise EOFError("Incomplete Wayfire message")
    result = json.loads(body)
    if isinstance(result, dict) and "error" in result:
        raise ValueError(result["error"])
    return result


def exchange(channel, reader, method, data):
    body = json.dumps({"method": method, "data": data}).encode()
    channel.sendall(HEADER.pack(len(body)) + body)
    return read_message(reader)


def request(method, data, socket_path=None, timeout=.6):
    with connection(socket_path, timeout) as (channel, reader):
        return exchange(channel, reader, method, data)


def place_geometry(app, view, work):
    width, height = view["width"], view["height"]
    x, y = work["x"], work["y"]
    spare_width = max(0, work["width"] - width)
    spare_height = max(0, work["height"] - height)
    if app == CONTROL:
        x += max(0, spare_width - 8)
        y += min(8, spare_height)
    elif app == SEARCH:
        x += spare_width // 2
        y += min(round(work["height"] * .13), spare_height)
    elif app in FILES:
        # Keep room for the compact Control Centre on a wide output. A normal
        # floating Files window can still be moved, resized, tiled or maximized.
        reserve = max(350, min(430, round(work["width"] * .25) + 32))
        if work["width"] < 1200 or width < 480 or spare_width < reserve:
            return None
        x += min(round(spare_width * .375), spare_width - reserve)
        y += spare_height // 2
    else:
        return None
    return dict(x=x, y=y, width=width, height=height)


def watch_windows():
    known = {}

    def place(view, initial_scan=False):
        app = view.get("app-id")
        if app not in (SEARCH, CONTROL) and app not in FILES:
            return
        if not view.get("mapped") or view.get("fullscreen") or view.get("tiled-edges") or view.get("parent", -1) != -1:
            return
        geo = view["geometry"]
        output = view["output-id"]
        key = (app, output, geo["width"], geo["height"])
        if app in FILES and (initial_scan or view["id"] in known):
            known[view["id"]] = key
            return
        if output < 0 or min(geo["width"], geo["height"]) <= 0 or known.get(view["id"]) == key:
            return
        work = request("window-rules/output-info", {"id": output}, timeout=4)["workarea"]
        target = place_geometry(app, geo, work)
        if target and geo != target:
            request("window-rules/configure-view", {"id": view["id"], "geometry": target}, timeout=4)
        known[view["id"]] = key

    with connection(timeout=4) as (channel, reader):
        exchange(channel, reader, "window-rules/events/watch", {"events": EVENTS})
        channel.settimeout(None)
        for view in request("window-rules/list-views", {}, timeout=4):
            place(view, initial_scan=True)
        while True:
            event = read_message(reader)
            view = event.get("view") or {}
            if event.get("event") == "view-unmapped":
                known.pop(view.get("id"), None)
            elif view:
                try:
                    place(view)
                except (ValueError, KeyError) as error:
                    # The window may already have vanished between event and request.
                    record_startup(f"Could not place a Wayfire window ({error}).")

def start_placement():
    def supervise():
        delay = .25
        while Path(os.environ["WAYFIRE_SOCKET"]).is_socket():
            try:
                watch_windows()
            except (OSError, EOFError, KeyError, ValueError) as error:
                if delay == .25:
                    record_startup(f"Retrying Wayfire window positioning ({error}).")
                time.sleep(delay)
                delay = min(4, delay * 2)

    threading.Thread(target=supervise, daemon=True, name="wayfire-placement").start()


def set_material(profile):
    """Removing stock blur also clears existing views' blur transformers."""
    with connection(timeout=3) as (channel, reader):
        def call(method, data):
            return exchange(channel, reader, method, data)

        pid = peer_pid(channel)
        patched = verified_refraction()
        refract = profile == "Liquid" and patched
        enabled = profile in ("Auto", "Frost") or refract
        if patched:
            call("wayfire/set-config-options", {"neinos-optics/refraction": False})
        current = call("wayfire/get-config-option", {"option": "core/plugins"})["value"].split()
        if enabled != ("blur" in current):
            plugins = current + ["blur"] if enabled else [plugin for plugin in current if plugin != "blur"]
            call("wayfire/set-config-options", {"core/plugins": " ".join(plugins)})
        if refract:
            deadline = time.monotonic() + 1.5
            while not mapped_refraction(pid):
                if time.monotonic() >= deadline:
                    raise ValueError("Wayfire did not map the verified refraction library")
                time.sleep(.05)
            call("wayfire/set-config-options", {"neinos-optics/refraction": True})


class MaterialController:
    """Coalesce preference changes without blocking input on the GTK thread."""
    def __init__(self, report):
        self.report = report
        self.updates = queue.Queue(maxsize=1)
        threading.Thread(target=self.run, name="wayfire-material", daemon=True).start()

    def select(self, profile):
        try:
            self.updates.get_nowait()
        except queue.Empty:
            pass
        self.updates.put_nowait(profile)

    def run(self):
        while True:
            profile = self.updates.get()
            try:
                set_material(profile)
                try:
                    result = subprocess.run(["neinos-materials"], capture_output=True, timeout=6, check=True)
                except subprocess.TimeoutExpired:
                    # Cold startup on a contended guest can delay the read-only
                    # probe after the compositor has already applied the mode.
                    result = subprocess.run(["neinos-materials"], capture_output=True, timeout=15, check=True)
                self.report(profile, json.loads(result.stdout).get("active") in ("Frost", "Liquid"))
            except (OSError, EOFError, KeyError, ValueError, subprocess.SubprocessError) as error:
                self.report(profile, False)
                record_startup(f"Wayfire material change failed ({error}).")
