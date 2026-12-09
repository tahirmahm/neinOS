"""Read-only CD observer. Drive user-visible Qt controls in the normal Wayland session."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import sqlite3
import sys
import time

OUT = Path.home() / "ferry-qa"
OUT.mkdir(mode=0o700, exist_ok=True)
# One graphical trial per clean boot, even if a terminal-launch acknowledgement is delayed.
try:
    (OUT / "start").touch(exist_ok=False)
except FileExistsError:
    sys.exit(0)

def save(name, value):
    path = OUT / name
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temp.replace(path)

def memory():
    return {k: int(v.split()[0]) for k, v in
            (line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
            if k in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}}

def servers():
    found = {}
    for p in Path("/proc").glob("[0-9]*"):
        try:
            if "llama-server" not in (p / "comm").read_text():
                continue
            status = dict(line.split(":", 1) for line in (p / "status").read_text().splitlines() if ":" in line)
            found[p.name] = int(status["VmRSS"].split()[0])
        except (FileNotFoundError, ProcessLookupError, PermissionError, KeyError):
            continue
    return found

def execute(report):
    from PySide6.QtCore import qVersion
    from PySide6.QtGui import QGuiApplication
    sys.path.insert(0, "/usr/share/neinos-kern/ui")
    from launch import load
    from models import ModelManager
    from store import Store
    from controls import Trial
    case = json.loads(Path(__file__).with_name("case.json").read_text())
    points = case["points"]
    assert hashlib.sha256(case["prompt"].encode()).hexdigest() == case["sha256"]
    report.update(case=case, uid=os.geteuid(), guest_arch=platform.machine(), kernel=platform.release(),
                  boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                  firmware_efi=Path("/sys/firmware/efi").is_dir(), cpu_count=os.cpu_count(),
                  memory_before_KiB=memory(), interfaces=[name for _, name in socket.if_nameindex()])
    assert report["guest_arch"] == "aarch64" and report["uid"] != 0 and report["firmware_efi"]
    assert report["cpu_count"] == 4 and report["interfaces"] == ["lo"]
    db = Store()
    manager = ModelManager()
    report["model_at_entry"] = manager.selected()
    report["model"] = next({k: row[k] for k in ("id","sha256","bytes","installed","bundled")} for row in manager.status()["models"] if row["selected"])
    report["existing_objectives"] = len(db.list())
    assert report["model_at_entry"] == "qwen3.5-2b" and report["model"]["bundled"] and report["existing_objectives"] == 0
    assert not servers()
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication(["Searchlight"])
    app.setApplicationName("Searchlight")
    app.setDesktopFileName("org.neinos.Searchlight")
    engine, bridge = load(app)
    window = engine.rootObjects()[0]
    ui = Trial(app, window, bridge)
    ui.wait(window.isExposed, 60)
    report.update(qt=qVersion(), platform=app.platformName(), window=[window.width(),window.height()])
    assert report["platform"].startswith("wayland")
    ui.click("createRoute")
    ui.enter("workspaceRequest", case["prompt"])
    ui.frame("request")
    started = time.monotonic()
    report["stage"] = "generating"
    save("progress.json", report)
    ui.click("generateButton")
    observations = report["samples"] = []
    last = -100.
    def sample():
        nonlocal last
        elapsed = time.monotonic()-started
        if elapsed-last < 12 or bridge.working != "generate":
            return
        last = elapsed
        details = ui.find("synthesisDetails").property("text")
        observations.append({"seconds":round(elapsed,2), "phase":ui.find("operationStage").property("text"),
                             "details":details[:160], "server_rss_KiB":servers(),"memory_KiB":memory()})
        if len(observations) == 3:
            ui.frame("pending")
        save("progress.json", report)
    try:
        try:
            ui.wait(lambda: not bridge.working, 1260, sample)
        finally:
            report["generation_wall_seconds"] = round(time.monotonic()-started,3)
        assert bridge.record.get("preview") == "new" and not db.list()
        ui.frame("draft")
        program = report["generated_program"] = bridge.record["program"]
        (first,) = [row["id"] for row in program["fields"] if row["kind"] == "number" and row["default"] == points[0][0]]
        (second,) = [row["id"] for row in program["fields"] if row["kind"] == "number" and row["default"] == points[0][1]]
        dependencies = {port for row in program["outputs"] for port in row["args"]}
        (result,) = [row["id"] for row in program["outputs"] if row["id"] not in dependencies]
        ui.verify_number(result, points[0][2], report)
        ui.click("saveButton")
        ui.wait(lambda: not bridge.working, 30)
        owner = bridge.record["id"]
        report["objective"] = owner
        snapshots = report["stored"] = []
        def check_stored(point, revision):
            row = db.get(owner)
            snapshots.append({k: row[k] for k in ("revision","values","results","trace")})
            assert row["revision"] == revision and [row["values"][first],row["values"][second],row["results"][result]] == point
        check_stored(points[0],1)
        for pos, key in enumerate((first,second)):
            ui.edit(key,points[pos+1][pos])
            ui.verify_number(result,points[pos+1][2],report)
            check_stored(points[pos+1],pos+2)
            ui.frame("edit-"+str(pos+1))
        report["receipts"] = db.revision_receipts(owner)
        report["passed"] = True
    except Exception:
        ui.frame("failed")
        report["visible_error"] = bridge.error[:360]
        raise
    finally:
        report["servers_after"] = servers()
        report["memory_after_KiB"] = memory()
        report["stored_count"] = len(db.list())
        source = sqlite3.connect(Path(db.path).resolve().as_uri()+"?mode=ro",uri=True)
        with contextlib.closing(source), contextlib.closing(sqlite3.connect(OUT/"objective.db")) as dest:
            source.backup(dest)
        if report["servers_after"]:
            report["passed"] = False
            raise RuntimeError("model server still resident after the interaction")

if __name__ == "__main__":
    report = {"passed":False,"oracle":[]}
    try:
        with (OUT/"compiler.log").open("w") as log:
            os.dup2(log.fileno(),2)
            execute(report)
    except Exception as exc:
        report.update(passed=False,error=f"{type(exc).__name__}: {exc}"[:360])
    save("result.json",report)
    os.sync()
    (OUT/"done").touch()
    os.sync()
