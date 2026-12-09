"""Drive EC2 Searchlight with ordinary Qt controls. All case data is synthetic."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import signal
import subprocess
import sys
import time
import traceback

sys.path.insert(0, "/tmp")
from trial import (Trial, QGuiApplication, QQuickWindow, Qt, QEvent, QKeyEvent,
                   QPointF, ModelManager, Store, check_limits, load, profile, walk)
from maintenance import Maintenance

OUT = Path("/mnt")
CASE = json.loads(Path("/tmp/oracle.json").read_text())
ALTERNATE = json.loads(Path("/tmp/rephrases.json").read_text())
PHASE = sys.argv[1]
REPORT = {"phase": PHASE, "actions": [], "oracle": [], "corrections": [], "passed": False}


def save(key, value):
    path = OUT / (key + ".json")
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def identity(key):
    return json.loads((OUT / (key + "-id.json")).read_text())["id"]


def port(record, group, label):
    matches = [p for p in record["program"][group] if p["label"].strip().casefold() == label.casefold()]
    if len(matches) != 1:
        raise ValueError(f"{label!r} matches {len(matches)} {group}")
    return matches[0]["id"]


def snapshot():
    db = Store()
    with sqlite3.connect(f"file:{db.path}?mode=ro", uri=True) as conn:
        check = conn.execute("PRAGMA integrity_check").fetchall()
        assert check == [("ok",)]
        versions = []
        for owner, revision, sha, blob in conn.execute(
                "SELECT owner, revision, sha256, record FROM objective_snapshot ORDER BY owner, revision"):
            assert hashlib.sha256(blob).hexdigest() == sha
            payload = json.loads(blob)
            assert payload["id"] == owner and payload["revision"] == revision
            versions.append([owner, revision, sha])
    return {"sqlite_integrity": check, "verified_snapshot_hashes": versions,
            "records": [db.get(item["id"]) for item in db.list()]}


class Session(Trial):
    def reveal(self, item):
        # Equivalent to scrolling a view to its control before a pointer click.
        parent = item.parentItem()
        while parent:
            y = parent.property("contentY")
            extent = parent.property("contentHeight")
            if y is not None and extent is not None and extent > parent.height():
                point = item.mapToItem(parent, QPointF(item.width()/2, item.height()/2))
                parent.setProperty("contentY", min(max(0, y + point.y() - parent.height()/2), extent-parent.height()))
                self.app.processEvents()
            parent = parent.parentItem()

    def click(self, name, *, by_text=False):
        item = self.find(name, by_text=by_text)
        self.reveal(item)
        REPORT["actions"].append({"click": name, "time": round(time.monotonic(), 3)})
        super().click(name, by_text=by_text)

    def done(self, seconds=15):
        self.wait(lambda: not self.bridge.working, seconds)

    def open(self, identifier):
        self.click("manageRoute")
        self.done()
        self.click("objective_" + identifier)
        self.done()
        assert self.bridge.record["id"] == identifier

    def choose(self, box, wanted):
        if box.property("currentValue") == wanted:
            return
        box.forceActiveFocus()
        for key in [Qt.Key_Home] + [Qt.Key_Down] * box.property("count"):
            for kind in (QEvent.KeyPress, QEvent.KeyRelease):
                self.app.sendEvent(box, QKeyEvent(kind, key, Qt.NoModifier))
            self.app.processEvents()
            if box.property("currentValue") == wanted:
                REPORT["actions"].append({"choose": wanted, "control": box.objectName()})
                return
        raise ValueError(f"Native selector {box.objectName()} does not offer {wanted}")

    def check_output(self, label, expected):
        self.verify_number(port(self.bridge.record, "outputs", label), expected, REPORT)

    def set_inputs(self, values, *, corrections=False):
        for label, wanted in values.items():
            field = port(self.bridge.record, "fields", label)
            old = self.bridge.record["values"][field]
            if old != wanted:
                if corrections:
                    REPORT["corrections"].append({"field": label, "generated": old, "operator_value": wanted})
                self.reveal(self.find("workspaceInput_" + field))
                self.edit(field, wanted)

    def draft(self, stage, prompt):
        if stage == "D":
            self.click("inspectButton")
            self.click("Extend…", by_text=True)
            edit, button = "extensionRequest", "previewExtension"
        else:
            self.click("createRoute")
            edit, button = "workspaceRequest", "generateButton"
        self.reveal(self.find(edit))
        self.enter(edit, prompt)
        self.frame(PHASE + "-request")
        REPORT["prompt"] = prompt
        self.click(button)
        began = time.monotonic()
        observed = REPORT["native_status"] = []
        def monitor():
            if self.bridge.working:
                state = (self.bridge.synthesisStage, self.bridge.synthesisDetails)
                if len(observed) < 120 and (not observed or tuple(observed[-1][1:]) != state):
                    observed.append([round(time.monotonic()-began, 2), *state])
        self.wait(lambda: not self.bridge.working, 1220, monitor)
        assert self.bridge.page == "workspace" and self.bridge.record.get("preview")
        REPORT["generation_seconds"] = round(time.monotonic()-began, 3)
        REPORT["generated"] = self.bridge.record
        self.frame(PHASE + "-generated")
        if self.find("inspectButton").property("text") == "Workspace":
            self.click("inspectButton")

    def commit_draft(self):
        self.click("saveButton")
        self.done()
        row = self.bridge.record
        assert row["id"] and not row.get("preview")
        self.frame(PHASE + "-saved")
        return row

    def combine(self, source, target, title, *, linked):
        b = self.bridge
        self.click("manageRoute")
        self.done()
        self.click("compositionToggle")
        self.click("objective_" + source["id"])
        self.click("objective_" + target["id"])
        if linked:
            self.click("connectionToggle")
            self.done()
            for box, value in (("connectionSource",source["id"]),
                               ("connectionOutput",port(source,"outputs",CASE["E"]["link"]["from_output"])),
                               ("connectionTarget",target["id"]),
                               ("connectionField",port(target,"fields",CASE["E"]["link"]["to_input"]))):
                self.choose(self.find(box), value)
            self.click("connectPorts")
        self.enter("compositionTitle", title)
        self.frame(PHASE + "-connections")
        self.click("combineButton")
        self.done()
        return b.record

    def authorize(self, source, target):
        self.open(target["id"])
        self.click("inspectButton")
        self.click("maintenanceToggle")
        self.done()
        self.click("chooseMaintenanceSource")
        self.done()
        self.choose(self.find("maintenanceSource"), source["id"])
        self.click("reviewMaintenanceSource")
        self.done()
        # The two port pickers are the only selectors with both roles on this page.
        boxes = [x for x in walk(self.window.contentItem()) if x.isVisible() and
                 x.property("valueRole") == "id" and x.property("textRole") == "label"]
        assert len(boxes) == 2, len(boxes)
        self.choose(boxes[0], port(source, "outputs", "Recognized credits"))
        self.choose(boxes[1], port(target, "fields", "Sponsored units"))
        self.click("authorizeMaintenance")
        self.done()
        auth = self.bridge.maintenance
        assert auth["state"] == "waiting" and auth["source_id"] == source["id"]
        REPORT["grant"] = auth
        self.frame(PHASE + "-authorized")


def normal(phase, ui):
    b = ui.bridge
    case = CASE["A_B"]
    model = ModelManager()
    if phase.startswith(("source", "recipient", "extension")):
        assert model.selected() == "qwen3.5-2b"
    if phase.startswith("source"):
        assert not Store().list()
        ui.draft("A_B", ALTERNATE["A_B"] if phase.endswith("retry") else case["prompt"])
        for i, point in enumerate(case["points"]):
            ui.set_inputs(dict(zip(case["field_labels"],point["inputs"])), corrections=i==0)
            ui.check_output(case["output_label"], point["output"])
        row = ui.commit_draft()
        save("source-id", {"id":row["id"]})
    elif phase.startswith("extension"):
        base = Store().get(identity("source"))
        ui.open(base["id"])
        assert b.record == base
        ui.check_output(case["output_label"], 24)
        ui.frame(phase + "-reopened")
        ui.draft("D", ALTERNATE["D"] if phase.endswith("retry") else CASE["D"]["prompt"])
        for key, value in base["values"].items():
            assert b.record["values"][key] == value, "extension lost saved data"
        for i, point in enumerate(CASE["D"]["points"]):
            ui.set_inputs(point["inputs"], corrections=i==0)
            for label in (case["output_label"],CASE["D"]["added_output"]):
                ui.check_output(label,point[label])
        updated = ui.commit_draft()
        assert updated["id"] == base["id"] and updated["revision"] == base["revision"] + 1
        save("extended-id", {"id":updated["id"]})
    elif phase.startswith("recipient"):
        e = CASE["E"]
        ui.draft("E", ALTERNATE["E"] if phase.endswith("retry") else e["recipient_prompt"])
        ctl = e["unlinked_control"]
        ui.set_inputs({k:v for k,v in ctl.items() if k != "Book budget"}, corrections=True)
        ui.check_output("Book budget", 14)
        # Discriminate a correct formula from one that happens to match the initial value.
        ui.set_inputs({"Sponsored units": 3})
        ui.check_output("Book budget", 21)
        ui.set_inputs({"Sponsored units": 2})
        ui.check_output("Book budget",14)
        record=ui.commit_draft()
        save("recipient-id",{"id":record["id"]})
    elif phase == "disable":
        ui.click("createRoute")
        ui.click("modelsRoute")
        ui.done()
        ui.click("Disable synthesis", by_text=True)
        ui.done()
        assert model.selected() == "disabled"
        ui.frame("disabled")
    elif phase in ("compose", "audit"):
        assert model.selected() == "disabled"
        db=Store()
        source, target = db.get(identity("extended")), db.get(identity("recipient"))
        combined=ui.combine(source,target,"Scholar sponsor allocation" if phase == "compose" else "Campus sponsor audit",linked=phase=="compose")
        assert combined["id"] not in (source["id"], target["id"])
        if phase == "compose":
            assert not any(p["label"].casefold()=="sponsored units" for p in combined["program"]["fields"])
            # Compare the actual inherited state before applying any edits.
            for i, point in enumerate(CASE["E"]["points"]):
                if i == 0:
                    for label,wanted in point["inputs"].items():
                        assert combined["values"][port(combined,"fields",label)] == wanted
                else:
                    ui.set_inputs(point["inputs"])
                ui.check_output("Recognized credits",point["Recognized credits"])
                ui.check_output("Book budget",point["Book budget"])
            for before in (source,target):
                assert db.get(before["id"]) == before
        else:
            ui.check_output("Book budget",14)
        save(phase+"-id",{"id":combined["id"]})
        ui.frame(phase + "-result")
    elif phase in ("grant-one", "grant-two"):
        assert model.selected()=="disabled"
        db=Store()
        ui.authorize(db.get(identity("extended")),db.get(identity("recipient" if phase=="grant-one" else "audit")))
    elif phase == "mutate":
        assert model.selected()=="disabled"
        ui.open(identity("extended"))
        ui.set_inputs({"Transfer credits": 13})
        ui.check_output("Recognized credits",41)
        ui.frame("changed-source")
    elif phase == "prime-race":
        assert model.selected() == "disabled"
        ui.open(identity("extended"))
        ui.set_inputs({"Transfer credits": 15})
        ui.check_output("Recognized credits", 43)
        ui.frame("race-queued-source")
    elif phase == "race":
        race(ui)
    elif phase == "replay":
        assert model.selected()=="disabled"
        ui.open(identity("compose"))
        ui.check_output("Book budget",243)
        ui.set_inputs({"Dollars per unit":8})
        ui.check_output("Book budget",216)
        ui.frame("model-off-edit")
    elif phase == "unavailable":
        assert model.selected()=="disabled"
        ui.click("createRoute")
        ui.enter("workspaceRequest","Create a calculation for a new campus budget.")
        ui.click("generateButton")
        until=time.monotonic()+15
        while b.working and time.monotonic()<until:
            ui.app.processEvents()
            time.sleep(.025)
        assert b.error and model.selected()=="disabled"
        REPORT["visible_error"] = b.error
        ui.frame("unavailable")
    else:
        raise ValueError(phase)
    REPORT["model_at_exit"] = model.selected()


def activate(phase):
    assert ModelManager().selected()=="disabled"
    db=Store()
    controls = ["recipient", "audit"]
    wanted=273 if phase=="activate-before" else 287
    before={n:db.get(identity(n))["revision"] for n in controls}
    daemon=subprocess.Popen(["/usr/bin/python3","-I","-B","/usr/share/neinos-kern/maintenance.py","serve"])
    try:
        until=time.monotonic()+30
        while time.monotonic()<until and daemon.poll() is None:
            rows={n:db.get(identity(n)) for n in controls}
            if all(row["revision"] > before[n] and row["results"][port(row,"outputs","Book budget")]==wanted for n,row in rows.items()):
                break
            time.sleep(.1)
        else:
            raise TimeoutError("Daemon failed to publish both expected budgets")
        REPORT["results"]={n: {"value":row["results"][port(row,"outputs","Book budget")],
                               "revision":row["revision"],"trace":row["trace"],
                               "maintenance":Maintenance().status(row["id"])} for n,row in rows.items()}
    finally:
        daemon.terminate()
        daemon.wait(timeout=5)


def race(ui):
    assert ModelManager().selected() == "disabled"
    db, authority = Store(), Maintenance()
    targets = {n: identity(n) for n in ("recipient", "audit")}
    source = identity("extended")
    ui.open(targets["recipient"])
    ui.click("inspectButton")
    ui.click("maintenanceToggle")
    ui.done()
    assert ui.bridge.maintenance["state"] == "waiting"

    def record(label):
        observation = {}
        for role, owner in targets.items():
            row = db.get(owner)
            observation[role] = {"revision": row["revision"], "value": row["results"][port(row, "outputs", "Book budget")],
                                 "receipts": db.revision_receipts(owner, 64), "authority": authority.status(owner)}
        observation["source_revision"] = db.get(source)["revision"]
        REPORT.setdefault("fence", {})[label] = observation
        return observation

    before = record("before_dispatch")
    assert all(before[n]["value"] == 287 and before[n]["authority"]["state"] == "waiting" for n in targets)
    # Both grants must be eligible in the same pass of the actual daemon.
    time.sleep(2.1)
    daemon = subprocess.Popen(["/usr/bin/python3", "-I", "-B", "/usr/share/neinos-kern/maintenance.py", "serve"])
    REPORT["daemon_pid"] = daemon.pid
    children = Path(f"/proc/{daemon.pid}/task/{daemon.pid}/children")
    stopped = False
    try:
        until = time.monotonic() + 8
        while time.monotonic() < until:
            current = children.read_text().split()
            if current:
                # The worker has started and the daemon has released its claim transaction.
                # Suspend just this test-owned coordinator, leaving the evaluator untouched.
                os.kill(daemon.pid, signal.SIGSTOP)
                stopped = True
                REPORT["inflight_worker_pids"] = [int(x) for x in current]
                break
            time.sleep(.0005)
        assert stopped, "missed the in-flight worker window"
        until = time.monotonic() + 2
        while time.monotonic() < until:
            pid, status = os.waitpid(daemon.pid, os.WUNTRACED | os.WNOHANG)
            if pid == daemon.pid and os.WIFSTOPPED(status) and os.WSTOPSIG(status) == signal.SIGSTOP:
                break
            time.sleep(.001)
        else:
            raise TimeoutError("daemon did not confirm SIGSTOP")
        paused = record("claimed_before_revoke")
        claims = {n: paused[n]["authority"]["attempt_id"] for n in targets}
        REPORT["claims"] = claims
        assert all(claims[n] and paused[n]["revision"] == before[n]["revision"] for n in targets)
        ui.click("Revoke", by_text=True)
        ui.done()
        assert ui.bridge.maintenance["state"] == "revoked"
        ui.frame("race-native-revocation")
        ui.click("Back", by_text=True)
        ui.done()
        ui.click("objective_" + source)
        ui.done()
        ui.set_inputs({"Transfer credits": 17})
        ui.check_output("Recognized credits", 45)
        ui.frame("race-superseding-source")
        fenced = record("revoked_and_source_changed_before_resume")
        assert fenced["recipient"]["authority"]["state"] == "revoked" and fenced["audit"]["authority"]["state"] == "running"
        assert fenced["source_revision"] == before["source_revision"] + 1
        assert all(fenced[n]["receipts"] == before[n]["receipts"] for n in targets)
        os.kill(daemon.pid, signal.SIGCONT)
        stopped = False
        until = time.monotonic() + 10
        while time.monotonic() < until:
            rows = {n: next(a for a in authority.status(owner)["attempts"] if a["id"] == claims[n]) for n,owner in targets.items()}
            if rows["recipient"]["state"] == "revoked" and rows["audit"]["state"] == "stale":
                break
            time.sleep(.01)
        else:
            raise TimeoutError("superseded claims did not reach revoked and stale states")
        record("terminal_attempts_after_resume")
        until = time.monotonic() + 12
        while time.monotonic() < until:
            live = db.get(targets["audit"])
            if live["revision"] > before["audit"]["revision"] and live["results"][port(live,"outputs","Book budget")] == 315:
                break
            time.sleep(.05)
        else:
            raise TimeoutError("the still-authorized target did not publish the new source")
        final = record("fresh_successor_published")
        assert final["recipient"]["value"] == 287 and final["recipient"]["receipts"] == before["recipient"]["receipts"]
        assert final["audit"]["revision"] == before["audit"]["revision"] + 1
        assert final["audit"]["value"] == 315
        assert final["audit"]["receipts"][1:] == before["audit"]["receipts"]
        assert final["audit"]["authority"]["last_source_revision"] == final["source_revision"]
        REPORT["rejected_prior_value"] = 301
    finally:
        if stopped and daemon.poll() is None:
            os.kill(daemon.pid, signal.SIGCONT)
        daemon.terminate()
        daemon.wait(timeout=5)


def main():
    ui=None
    try:
        REPORT.update(profile())
        check_limits(REPORT)
        if PHASE.startswith("activate-"):
            activate(PHASE)
        else:
            app=QGuiApplication([sys.argv[0]])
            app.setApplicationName("Searchlight")
            engine,bridge=load(app)
            window=engine.rootObjects()[0]
            assert isinstance(window,QQuickWindow)
            ui=Session(app,window,bridge)
            ui.wait(window.isExposed)
            normal(PHASE,ui)
        REPORT["passed"]=True
    except Exception as exc:
        REPORT["error"]=str(exc) or type(exc).__name__
        REPORT["traceback"]=traceback.format_exc(limit=5)
        if ui:
            ui.frame(PHASE+"-failed")
    finally:
        REPORT["database_after"]=snapshot()
        REPORT["memory_peak_bytes"]=int(Path("/sys/fs/cgroup/memory.peak").read_text())
        save(PHASE,REPORT)
    return 0 if REPORT["passed"] else 1


if __name__=="__main__":
    sys.exit(main())
