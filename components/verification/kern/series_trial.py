#!/usr/bin/env python3
"""Verify a preregistered numeric-list request through actual native Searchlight controls."""
import argparse
import hashlib
import json
import os
import socket
from pathlib import Path
import sys
import time

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, Qt, qVersion
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

from acceptance import identities, write_new
from native_trial import Driver, walk


def check(driver, inputs, wanted):
    r = driver.bridge.record
    fields = identities(r["program"]["fields"])
    outputs = identities(r["program"]["outputs"])
    for label, expect in inputs.items():
        key = fields[label.casefold()]
        if r["values"][key] != expect:
            raise ValueError(f"{label} displays {r['values'][key]!r}, expected {expect!r}")
    key = outputs["retained offsets"]
    if r["results"][key] != wanted:
        raise ValueError(f"Retained offsets gave {r['results'][key]!r}, expected {wanted!r}")
    text = driver.item("workspaceResult_" + key).property("text")
    if [float(v) for v in text.split(",")] != wanted:
        raise ValueError(f"native result label {text!r} disagrees with saved numeric list")
    charts = [item for item in walk(driver.window.contentItem()) if item.isVisible()
              and item.metaObject().indexOfProperty("zeroY") >= 0 and item.property("label") == "Retained offsets"]
    if len(charts) != 1:
        raise ValueError(f"expected exactly one native Retained offsets chart, found {len(charts)}")
    chart = charts[0]
    bars = sorted((i for i in chart.childItems() if i.metaObject().indexOfProperty("slotWidth") >= 0),
                  key=lambda item: item.property("index"))
    geometry = [{"value": i.property("modelData"), "x": i.x(), "y": i.y(), "height": i.height()} for i in bars]
    if [b["value"] for b in geometry] != wanted:
        raise ValueError("the visible chart does not contain the expected ordered bars")
    zero = chart.property("zeroY")
    for bar in geometry:
        if bar["value"] and bar["height"] <= 0:
            raise ValueError("nonzero bar has zero height")
        boundary = bar["y"] if bar["value"] <= 0 else bar["y"] + bar["height"]
        if abs(boundary - zero) > .01:
            raise ValueError("bar starts on the wrong side of zero")
    return {"text": text, "zero_y": zero, "bars": geometry}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("generate", "edit"))
    parser.add_argument("--prior", type=Path)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--ui", type=Path, default=Path("/usr/share/neinos-kern/ui"))
    args = parser.parse_args()
    args.evidence.mkdir(exist_ok=False, mode=0o700)
    sys.path.insert(0, str(args.ui.resolve(strict=True)))
    import launch
    from models import ModelManager
    from store import Store

    prereg = Path(__file__).parent / "evidence/number-series/preregistered.json"
    case = json.loads(prereg.read_text())
    app = QGuiApplication([sys.argv[0]])
    engine, bridge = launch.load(app)
    driver = Driver(engine.rootObjects()[0], bridge, args.evidence)
    data = {"phase": args.phase, "outcome": "failed", "preregistered_sha256": hashlib.sha256(prereg.read_bytes()).hexdigest(),
            "qt": qVersion(), "platform": app.platformName(), "cpu_affinity": sorted(os.sched_getaffinity(0)),
            "nice": os.getpriority(os.PRIO_PROCESS, 0), "model": ModelManager().selected(), "interfaces": [name for _, name in socket.if_nameindex()],
            "net_namespace": os.readlink("/proc/self/ns/net")}
    try:
        driver.frame("home")
        db = Store()
        if args.phase == "generate":
            if db.list() or data["model"] != "qwen3.5-2b":
                raise ValueError("expected an empty user database and the preinstalled 2B model")
            driver.click("commandInput")
            driver.paste(case["prompt"])
            QTest.keyClick(driver.window, Qt.Key_Return)
            QTest.qWait(120)
            if driver.item("workspaceRequest").property("text") != case["prompt"]:
                raise ValueError("preregistered request changed before submission")
            driver.frame("request")
            start = time.monotonic()
            driver.click("generateButton")
            try:
                driver.wait()
            finally:
                data["generation_s"] = round(time.monotonic() - start, 3)
            driver.frame("draft")
            data["proposed"] = bridge.record
            if bridge.record.get("preview") != "new" or db.list():
                raise ValueError("unapproved draft was stored or skipped")
            data["chart"] = check(driver, case["inputs"], case["expected"]["Retained offsets"])
            driver.click("saveButton")
            driver.wait()
            driver.frame("saved")
            data["saved"] = db.get(bridge.record["id"])
            if data["saved"] != bridge.record:
                raise ValueError("Save published a different Objective")
        else:
            if not args.prior or data["model"] != "disabled":
                raise ValueError("disable the model and supply the previous generation result")
            prior = json.loads(args.prior.read_text())["saved"]
            driver.click("manageRoute")
            driver.wait()
            driver.click("objective_" + prior["id"])
            driver.wait()
            if bridge.record != prior:
                raise ValueError("Objective changed before reopening")
            driver.frame("reopened")
            data["charts"] = [check(driver, case["inputs"], case["expected"]["Retained offsets"])]
            fields = identities(prior["program"]["fields"])
            values = dict(case["inputs"])
            data["edits"] = []
            for edit in case["edits"]:
                if "set_list_row" in edit:
                    n = edit["set_list_row"]
                    target = "seriesInput_" + fields["offsets"] + "_" + str(n)
                    value = edit["value"]
                    values["Offsets"][n] = value
                else:
                    target = "workspaceInput_" + fields["cutoff"]
                    value = edit["set_cutoff"]
                    values["Cutoff"] = value
                item = driver.item(target)
                for _ in range(12):
                    center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
                    if center.y() < driver.window.height() - 34:
                        break
                    pos = QPointF(driver.window.width() * .28, driver.window.height() * .72)
                    QTest.wheelEvent(driver.window, pos, QPoint(0, -120))
                    QTest.qWait(120)
                driver.click(target)
                if not item.hasActiveFocus():
                    # Qt keyboard traversal can reach a field when a flick is settling.
                    for _ in range(40):
                        QTest.keyClick(driver.window, Qt.Key_Tab)
                        QTest.qWait(20)
                        if item.hasActiveFocus():
                            break
                if not item.hasActiveFocus():
                    driver.frame("focus-failure")
                    raise RuntimeError(f"unable to focus native input {target} with the pointer or keyboard")
                driver.paste(str(value))
                driver.frame("edit-" + str(prior["revision"]))
                driver.click("applyButton")
                driver.wait()
                data["charts"].append(check(driver, values, edit["expected"]))
                record = db.get(prior["id"])
                if record != bridge.record or record["program"] != prior["program"] or record["revision"] <= prior["revision"]:
                    raise ValueError("edit failed to persist the unchanged program with a new revision")
                data["edits"].append(record)
                driver.frame("revision-" + str(record["revision"]))
                prior = record
        data["outcome"] = "passed"
    except Exception as exc:
        data["error"] = str(exc)
        raise
    finally:
        write_new(args.evidence / (args.phase + ".json"), data)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    main()
