#!/usr/bin/env python3
"""Replay real acquired SIS through native Searchlight, the daemon, and publication fences."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from unittest.mock import patch as replace_method

KERN = Path(os.environ.get("QA_KERN_ROOT", "/usr/share/neinos-kern"))
sys.path[:0] = [str(KERN), str(KERN / "ui")]
HERE = Path(__file__).resolve().parent
PRINT = HERE / "evidence/formula-host/native/generate.json"
THESIS = HERE / "evidence/formula-host/transfer/acquired.json"
PATCH = HERE / "evidence/formula-host/native/extension/extension.json"


def read(path):
    return json.loads(path.read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def until(condition, timeout=12):
    stop = time.monotonic() + timeout
    while time.monotonic() < stop:
        value = condition()
        if value:
            return value
        time.sleep(.025)
    raise RuntimeError("The live condition did not occur before the timeout")


def archive(store, owner):
    # Independently hash each stored byte string, including older revisions.
    with sqlite3.connect(store.path) as db:
        rows = db.execute("SELECT revision,sha256,record FROM objective_snapshot WHERE owner=? ORDER BY revision DESC", (owner,)).fetchall()
    result = []
    for revision, sha, blob in rows:
        rec = json.loads(blob)
        assert rec["id"] == owner and rec["revision"] == revision and digest(blob) == sha
        result.append({"revision": revision, "sha256": sha})
    assert store.revision_receipts(owner, 64) == result
    assert result[0]["revision"] == store.get(owner)["revision"]
    return result


def authority(store):
    tables = ("objective", "objective_snapshot", "capability_version", "capability_state", "literal_node_result")
    with sqlite3.connect(store.path) as db:
        return {name: digest(repr(sorted(db.execute(f"SELECT * FROM {name}"))).encode()) for name in tables}


def native(phase, directory):
    from PySide6.QtCore import QCoreApplication, QEvent, QMetaObject, qVersion
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    from native_trial import Driver, walk
    import launch

    ids = read(directory / "ids.json")
    app = QGuiApplication([sys.argv[0]])
    engine, bridge = launch.load(app)
    window = engine.rootObjects()[0]
    driver = Driver(window, bridge, directory)
    QTest.qWait(120)

    def invoke(control):
        assert control.isEnabled() and QMetaObject.invokeMethod(control, "click")
        QTest.qWait(90)
        driver.wait()

    def combo_value(box, value):
        for i in range(box.property("count")):
            box.setProperty("currentIndex", i)
            if box.property("currentValue") == value:
                return
        raise RuntimeError(f"Native selector has no {value}")

    result = {"pid": os.getpid(), "qt": qVersion(), "platform": app.platformName()}
    try:
        if phase == "authorize":
            for index, owner in enumerate(ids["targets"], 1):
                bridge.open(owner)
                driver.wait()
                # Reset workspace inspection state by re-entering through Searchlight.
                invoke(driver.item("inspectButton"))
                invoke(driver.item("maintenanceToggle"))
                invoke(driver.item("chooseMaintenanceSource"))
                chooser = driver.item("maintenanceSource")
                combo_value(chooser, ids["source"])
                invoke(driver.item("reviewMaintenanceSource"))
                boxes = [x for x in walk(window.contentItem())
                         if x.isVisible() and x.property("valueRole") == "id" and x.property("textRole") == "label"]
                assert len(boxes) == 2
                combo_value(boxes[0], "out_weekly_pages")
                combo_value(boxes[1], "in_spoilage")
                authorize = driver.item("authorizeMaintenance")
                for item in walk(window.contentItem()):
                    if item.isVisible() and item.property("contentY") is not None:
                        height = item.property("contentHeight")
                        if height is not None and height > item.height():
                            item.setProperty("contentY", height - item.height())
                QTest.qWait(120)
                driver.frame(f"grant-{index}")
                invoke(authorize)
                status = bridge.maintenance
                assert status["state"] == "waiting" and status["source_id"] == ids["source"] and status["target_field"] == "in_spoilage"
                bridge.go("command")
                QTest.qWait(100)
        else:
            bridge.open(ids["targets"][1])
            driver.wait()
            assert float(driver.item("workspaceResult_out_usable_impressions").property("text")) == 269
            driver.click("workspaceInput_in_sheets")
            driver.paste("20")
            driver.click("applyButton")
            driver.wait()
            result["rendered_after_edit"] = float(driver.item("workspaceResult_out_usable_impressions").property("text"))
            assert result["rendered_after_edit"] == 424
            driver.frame("reopened-edit")
            driver.click("inspectButton")
            bridge.history()
            driver.wait()
            result["visible_receipts"] = [dict(x) for x in bridge.receipts]
            driver.frame("receipt-list")
            bridge.prepare("Create a new illustration inventory with adjustable stock totals")
            bridge.generate(bridge.request)
            until(lambda: (QGuiApplication.processEvents() or True) and not bridge.working)
            result["synthesis_error"] = bridge.error
            assert "disabl" in bridge.error.lower()
            driver.frame("offline-error")
        save(directory / f"{phase}.json", result)
    finally:
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def run(directory):
    from maintenance import Maintenance
    from models import ModelManager
    from store import Store, RevisionConflict

    directory.mkdir(mode=0o700, exist_ok=False)
    store = Store()
    assert store.list() == [], "use an empty private XDG_DATA_HOME"
    manager = ModelManager()
    manager.disable()
    assert manager.selected() == "disabled"
    assert not list((KERN / "models").glob("*.gguf"))
    links = socket.if_nameindex()
    assert {name for _, name in links} == {"lo"}, "run in an isolated offline guest or network namespace"
    printing = read(PRINT)["record"]
    thesis = read(THESIS)["sources"][0]
    patch = read(PATCH)["preview"]["patch"]
    source = store.create(thesis["prompt"], thesis["program"])
    a, b = [store.create(printing["prompt"], printing["program"])["id"] for _ in range(2)]
    ids = {"source": source["id"], "targets": [a, b]}
    save(directory / "ids.json", ids)
    events = []
    start = time.monotonic()

    def event(name, **details):
        events.append({"at_s": round(time.monotonic() - start, 3), "event": name, **details})

    def ui(phase):
        subprocess.run([sys.executable, "-B", __file__, phase, str(directory)], check=True)
        result = read(directory / f"{phase}.json")
        assert not Path(f"/proc/{result['pid']}").exists()
        return result

    event("Native Searchlight authorized two source revisions, then exited", **ui("authorize"))
    service = Maintenance()
    cmd = [sys.executable, "-B", str(KERN / "maintenance.py"), "serve"]
    daemon = subprocess.Popen(cmd)
    try:
        def activated(revision):
            return all(service.status(owner)["last_source_revision"] == revision for owner in (a, b))

        for revision, expected in ((1, 325), (2, 297)):
            if revision == 2:
                # The service remains alive after Searchlight exits. Wait for inotify/select
                # sleep, and allow both real cooldowns to expire before one DB change.
                def sleeping():
                    channel = Path(f"/proc/{daemon.pid}/wchan").read_text()
                    return channel if "poll" in channel or "select" in channel else ""
                slept = until(sleeping)
                time.sleep(2.1)
                source = store.update(source["id"], {"in_days": 6}, 1)
                event("Source changed during closed-window service wait", pid=daemon.pid, wait_channel=slept, command=cmd, weekly_pages=source["results"]["out_weekly_pages"])
            def completed():
                if daemon.poll() is not None:
                    raise RuntimeError("The maintenance service exited prematurely")
                return activated(revision)

            until(completed)
            records = [store.get(owner) for owner in (a, b)]
            rows = [service.status(owner)["attempts"][0] for owner in (a, b)]
            assert all(rec["results"]["out_usable_impressions"] == expected and rec["results"]["step_1"] == 465
                       and "step_1" in rec["trace"]["reused"] for rec in records)
            assert all(row["state"] == "committed" and row["source_revision"] == revision for row in rows)
            assert (sum(row["dispatches"] for row in rows), sum(row["shared"] for row in rows)) == (1, 1)
            assert sorted([r["trace"]["shared"] for r in records]) == [[], ["out_usable_impressions"]]
            event("Both subscribers committed", source_revision=revision, value=expected, retained_product=465,
                  journal=rows, traces=[rec["trace"] for rec in records])
    finally:
        daemon.terminate()
        daemon.wait(timeout=5)

    # Control exactly when a completed candidate attempts to commit. All execution
    # and transactions are production code. No mock clock or simulated worker.
    child = store.create(printing["prompt"], printing["program"])
    service.authorize(child["id"], "in_spoilage", a, "out_usable_impressions", target_revision=1, source_revision=3, min_interval=1)
    def prepare_child():
        jobs = service._claim()
        assert len(jobs) == 1 and jobs[0].target["id"] == child["id"]
        job = jobs[0]
        updated = store._prepare_update(job.target, {job.field: job.value}, field_versions={job.field: job.source})
        assert updated["trace"]["dispatches"] == 1
        return job, updated

    job, candidate = prepare_child()
    before = archive(store, child["id"])
    assert job.observations == {source["id"]: 2, a: 3}
    source = store.update(source["id"], {"in_days": 7}, 2)
    outcome = service._finish(job, candidate, "", (1, 0))
    assert outcome == "stale_lineage" and archive(store, child["id"]) == before
    event("Ancestor changed after child evaluation", checked=job.observations, actual_root_revision=source["revision"], rejected=outcome, receipts=before)
    time.sleep(2.1)
    refreshed = service.run_once()
    assert len(refreshed) == 2 and all(r["outcome"] == "committed" for r in refreshed)
    assert all(store.get(t)["results"]["out_usable_impressions"] == 269 for t in (a, b))
    job, candidate = prepare_child()
    service.revoke(a)
    outcome = service._finish(job, candidate, "", (1, 0))
    assert outcome == "unauthorized" and archive(store, child["id"]) == before and service.status(child["id"])["state"] == "suspended"
    event("Ancestor grant revoked after child evaluation", rejected=outcome, child_status="suspended", receipts=before)
    listed = len(store.list())
    reopened = ui("reopen")
    assert len(store.list()) == listed and store.get(b)["results"]["out_usable_impressions"] == 424
    event("Second native process edited with disabled provider", **reopened)

    # Storage fault during publication. The QA trigger only exists in this throwaway DB.
    owner = child["id"]
    initial = store.get(owner)
    initial_state = authority(store)
    with sqlite3.connect(store.path) as db:
        db.execute("CREATE TRIGGER qa_archive_write_failure BEFORE INSERT ON objective_snapshot BEGIN SELECT RAISE(ABORT,'QA archive write failure'); END")
    try:
        try:
            store.apply_patch(owner, patch, 1)
        except sqlite3.IntegrityError as exc:
            assert str(exc) == "QA archive write failure"
        else:
            raise AssertionError("archival write unexpectedly succeeded")
        assert authority(store) == initial_state and archive(store, owner) == before
    finally:
        with sqlite3.connect(store.path) as db:
            db.execute("DROP TRIGGER qa_archive_write_failure")
    event("Archive failure rolled back definition write, pointer, receipts and cache", authority_table_digests=initial_state)
    upgraded = store.apply_patch(owner, patch, 1)
    restored = store.rollback(owner, 1, upgraded["revision"])
    assert upgraded["results"]["out_ext1_weekly_usable_impress"] == 1329
    assert restored["revision"] == 3 and restored["program"] == initial["program"] and restored["results"] == initial["results"]
    receipts = archive(Store(), owner)
    try:
        store.update(owner, {"in_sheets": 2}, 1)
    except RevisionConflict:
        pass
    else:
        raise AssertionError("stale writer unexpectedly succeeded")
    assert archive(Store(), owner) == receipts and receipts[-1] == before[-1]
    event("Valid extension and restore keep all three independently hashed receipts; stale write rejected", receipts=receipts)

    # Force a *real* deadline crossing between archival insertion and the final
    # time check. Both the actual Store write and the SQLite SAVEPOINT run.
    service.authorize(owner, "in_spoilage", source["id"], "out_weekly_pages",
                      target_revision=3, source_revision=3, deadline_seconds=2)
    stable = authority(store)
    publish = service.store._publish
    staged = {}

    def cross_deadline(db, updated, revision):
        publish(db, updated, revision)
        row = db.execute("SELECT revision,sha256,record FROM objective_snapshot WHERE owner=? AND revision=?",
                         (owner, revision + 1)).fetchone()
        assert row and digest(row[2]) == row[1]
        staged.update(revision=row[0], sha256=row[1])
        until_time = service.status(owner)["attempts"][0]["deadline_at"] + .05
        time.sleep(max(0, until_time - time.time()))

    with replace_method.object(service.store, "_publish", cross_deadline):
        late = service.run_once()
    assert len(late) == 1 and late[0]["outcome"] == "late" and staged["revision"] == 4
    assert authority(store) == stable and archive(store, owner) == receipts
    event("Real deadline crossed after staging receipt and registry writes",
          rejected="late", staged_then_rolled_back=staged, visible_revisions=[x["revision"] for x in receipts],
          attempt=service.status(owner)["attempts"][0])

    save(directory / "session.json", {"architecture": os.uname().machine, "interfaces": links, "selected_model": manager.selected(),
         "acquisition_sha256": {str(p.relative_to(HERE)): digest(p.read_bytes()) for p in (PRINT, THESIS, PATCH)}, "events": events})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("session", "authorize", "reopen"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.phase == "session":
        run(args.directory)
    else:
        native(args.phase, args.directory)
