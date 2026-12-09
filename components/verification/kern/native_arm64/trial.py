"""One real installed Searchlight process per phase. Requires the constrained EC1 namespace."""
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import socket
import sys
import time

from PySide6.QtCore import QEvent, QPointF, Qt, qVersion
from PySide6.QtGui import QGuiApplication, QInputMethodEvent, QKeyEvent, QMouseEvent
from PySide6.QtQuick import QQuickWindow

UI = Path("/usr/share/neinos-kern/ui")
sys.path.insert(0, str(UI))
from launch import load
from models import ModelManager
from store import Store

OUT = Path("/mnt")
PROMPT = ("I run a seed library. Make me a worksheet that adds returned packets and donated packets so I can "
          "see how many packets arrived. Start with 17 returned packets and 8 donated packets.")


def write(name, data):
    with (OUT / name).open("x") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def profile():
    cgroup = Path("/sys/fs/cgroup")
    memory = int((cgroup / "memory.max").read_text())
    swap = int((cgroup / "memory.swap.max").read_text())
    quota, period = map(int, (cgroup / "cpu.max").read_text().split())
    affinity = sorted(os.sched_getaffinity(0))
    nics = [name for _, name in socket.if_nameindex()]
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    routes = [line.split()[1] for line in Path("/proc/net/route").read_text().splitlines()[1:] if line.strip()]
    blocked = {}
    for family in (socket.AF_INET, socket.AF_INET6):
        try:
            with socket.socket(family, socket.SOCK_STREAM):
                blocked[family.name] = False
        except OSError as exc:
            blocked[family.name] = exc.errno in (errno.EPERM, errno.EACCES, errno.EAFNOSUPPORT)
    return {"architecture": platform.machine(), "kernel": platform.release(), "uid": os.geteuid(),
            "network_interfaces": nics, "ipv4_routes": len(routes), "internet_families_blocked": blocked,
            "root_read_only": bool(os.statvfs("/").f_flag & os.ST_RDONLY), "cpu_affinity": affinity,
            "effective_capabilities": int(status["CapEff"].strip(), 16),
            "no_new_privileges": int(status["NoNewPrivs"].strip()),
            "runner_credentials_present": any(k.startswith(("GITHUB_", "GH_", "ACTIONS_")) for k in os.environ),
            "cpu_quota": quota, "cpu_period": period, "memory_limit_bytes": memory, "swap_limit_bytes": swap,
            "process_id": os.getpid(), "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            "qt": qVersion(), "graphics": "Qt Quick software, offscreen"}


def check_limits(row):
    assert row["memory_limit_bytes"] == 2**32 and row["swap_limit_bytes"] == 0, "4 GiB/no-swap limit missing"
    assert row["cpu_quota"] == 4 * row["cpu_period"] and len(row["cpu_affinity"]) == 4, "four-CPU limit missing"
    assert all(row["internet_families_blocked"].values()) and row["ipv4_routes"] == 0, "network access available"
    assert row["uid"] > 0 and row["effective_capabilities"] == 0 and row["no_new_privileges"], "privileged child"
    assert row["architecture"] == "aarch64" and row["root_read_only"], "expected ARM64 read-only userspace"
    assert not row["runner_credentials_present"], "unexpected runner variables"


def walk(item):
    yield item
    for child in item.childItems():
        yield from walk(child)


class Trial:
    def __init__(self, app, window, bridge):
        self.app, self.window, self.bridge = app, window, bridge

    def wait(self, test, seconds=10):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.app.processEvents()
            if self.bridge.error:
                raise RuntimeError(self.bridge.error[:240])
            if test():
                return
            time.sleep(0.02)
        raise TimeoutError("Timed out waiting for the installed Searchlight control")

    def find(self, key, *, by_text=False):
        for item in walk(self.window.contentItem()):
            if item.isVisible() and (item.property("text") if by_text else item.objectName()) == key:
                return item
        raise ValueError(f"Native control missing: {key}")

    def click(self, name, *, by_text=False):
        item = self.find(name, by_text=by_text)
        assert item.isEnabled(), "Disabled native control"
        point = item.mapToScene(QPointF(item.width()/2, item.height()/2))
        assert 0 <= point.x() < self.window.width() and 0 <= point.y() < self.window.height()
        global_point = QPointF(self.window.mapToGlobal(point.toPoint()))
        for event, buttons in ((QEvent.MouseButtonPress, Qt.LeftButton), (QEvent.MouseButtonRelease, Qt.NoButton)):
            mouse = QMouseEvent(event, point, global_point, Qt.LeftButton, buttons, Qt.NoModifier)
            self.app.sendEvent(self.window, mouse)
        self.app.processEvents()

    def enter(self, name, text):
        field = self.find(name)
        field.forceActiveFocus()
        for event in (QEvent.KeyPress, QEvent.KeyRelease):
            self.app.sendEvent(field, QKeyEvent(event, Qt.Key_A, Qt.ControlModifier))
        data = QInputMethodEvent()
        data.setCommitString(text)
        self.app.sendEvent(field, data)
        self.app.processEvents()
        assert field.property("text") == text, "Qt editable field differs from submitted input"

    def frame(self, name):
        self.app.processEvents()
        assert self.window.grabWindow().save(str(OUT / (name + ".png")))

    def verify_number(self, key, expected, report):
        stored = self.bridge.record["results"][key]
        visible = self.find("workspaceResult_" + key).property("text")
        assert type(stored) in (float, int) and math.isfinite(stored)
        rendered = float(visible)
        report["oracle"].append({"expected": expected, "rendered": rendered, "stored": stored})
        assert rendered == stored == expected, "Generated arithmetic disagrees with the preregistered oracle"

    def edit(self, field, value):
        self.enter("workspaceInput_" + field, str(value))
        self.click("applyButton")
        self.wait(lambda: not self.bridge.working)
        assert self.bridge.record["values"][field] == value


def run(phase, report, manager, ui):
    b = ui.bridge
    db = Store()
    if phase == "generate":
        assert manager.selected() == "qwen3.5-2b" and not db.list()
        ui.click("createRoute")
        ui.enter("workspaceRequest", PROMPT)
        ui.frame("request")
        report["request_sha256"] = hashlib.sha256(PROMPT.encode()).hexdigest()
        assert report["request_sha256"] == "bcdbc62b3465637c4f5a5ea7a07b53ec48b33fdc2b48a301b667dff0a9e842e5"
        began = time.monotonic()
        ui.click("generateButton")
        try:
            ui.wait(lambda: not b.working, 390)
        finally:
            report["generation_wall_seconds"] = round(time.monotonic() - began, 3)
        assert b.record.get("preview") == "new" and not db.list()
        ui.frame("generated")
        program = b.record["program"]
        # Identify editable ports by the two distinct registered defaults; the
        # result is the unique terminal output, independent of its observed value.
        (returned,) = [row["id"] for row in program["fields"] if row["kind"] == "number" and row["default"] == 17]
        (donated,) = [row["id"] for row in program["fields"] if row["kind"] == "number" and row["default"] == 8]
        used = {port for row in program["outputs"] for port in row["args"]}
        (result,) = [row["id"] for row in program["outputs"] if row["id"] not in used]
        ui.verify_number(result, 25, report)
        ui.edit(returned, 20)
        ui.verify_number(result, 28, report)
        ui.click("saveButton")
        ui.wait(lambda: not b.working)
        report.update(objective=b.record["id"], revision=b.record["revision"], donated=donated, result=result)
        assert len(db.list()) == 1 and db.get(report["objective"])["results"][result] == 28
        ui.frame("saved")
        b.go("models")
        ui.wait(lambda: not b.working)
        ui.click("Disable synthesis", by_text=True)
        ui.wait(lambda: not b.working)
        assert manager.selected() == "disabled"
        ui.frame("disabled")
    else:
        prior = json.loads((OUT / "generate.json").read_text())
        assert prior["passed"] and prior["process_id"] != os.getpid() and prior["boot_id"] == report["boot_id"]
        assert manager.selected() == "disabled" and len(db.list()) == 1
        ui.click("manageRoute")
        ui.wait(lambda: not b.working)
        ui.click("objective_" + prior["objective"])
        ui.wait(lambda: not b.working)
        ui.verify_number(prior["result"], 28, report)
        ui.edit(prior["donated"], 3)
        ui.verify_number(prior["result"], 23, report)
        report.update(objective=b.record["id"], revision=b.record["revision"])
        assert b.record["revision"] == prior["revision"] + 1 and manager.selected() == "disabled"
        assert db.get(prior["objective"])["results"][prior["result"]] == 23
        ui.frame("reopened-edit")
    report["model_at_exit"] = manager.selected()


def main():
    (phase,) = sys.argv[1:]
    assert phase in ("generate", "reopen")
    report = {"phase": phase, "passed": False, "oracle": []}
    ui = None
    try:
        report.update(profile())
        check_limits(report)
        app = QGuiApplication([sys.argv[0]])
        app.setApplicationName("Searchlight")
        engine, bridge = load(app)
        window = engine.rootObjects()[0]
        assert isinstance(window, QQuickWindow)
        ui = Trial(app, window, bridge)
        ui.wait(window.isExposed)
        run(phase, report, ModelManager(), ui)
        report["passed"] = True
    except Exception as exc:
        report["error"] = (type(exc).__name__ + ": " + str(exc))[:256]
        if ui:
            ui.frame(phase + "-failed")
    finally:
        report["memory_peak_bytes"] = int(Path("/sys/fs/cgroup/memory.peak").read_text())
        write(phase + ".json", report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
