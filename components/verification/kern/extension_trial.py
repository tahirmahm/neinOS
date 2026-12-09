#!/usr/bin/env python3
"""Exercise a new natural-language addition to the previously generated printing Objective."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt, qVersion
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

from acceptance import identities, write_new
from native_trial import Driver, walk


PROMPT = ("Add a numeric input named Shifts initially set to 3. "
          "Add a result named Weekly usable impressions that multiplies the existing "
          "Usable impressions by Shifts. Preserve the existing calculations and inputs.")


def click_label(driver, label):
    for item in walk(driver.window.contentItem()):
        if (item.isEnabled() and item.isVisible() and str(item.property("text")).replace("&", "") == label
                and item.metaObject().indexOfSignal("clicked()") >= 0):
            center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
            QTest.mouseClick(driver.window, Qt.LeftButton, Qt.NoModifier, center)
            QTest.qWait(90)
            return
    available = [item.property("text") for item in walk(driver.window.contentItem())
                 if item.isVisible() and item.metaObject().indexOfSignal("clicked()") >= 0]
    raise RuntimeError(f"could not locate the native {label} control among {available}")


def replay(driver, snapshot, original):
    from models import ModelManager
    from store import Store

    if ModelManager().selected() != "disabled":
        raise RuntimeError("disable synthesis before replaying the extension")
    record = snapshot["saved"]
    if driver.bridge.record != record:
        raise ValueError("the saved extension changed before the new process opened it")
    fields = identities(record["program"]["fields"])
    outputs = identities(record["program"]["outputs"])
    driver.click("workspaceInput_" + fields["shifts"])
    driver.paste("5")
    driver.click("applyButton")
    driver.wait()
    edited = driver.bridge.record
    output = outputs["weekly usable impressions"]
    expected = 5 * int(original["rendered"])
    if (edited["id"] != original["id"] or edited["results"][output] != expected
            or float(driver.item("workspaceResult_" + output).property("text")) != expected):
        raise ValueError("the disabled-model edit disagrees with the independent oracle")
    driver.frame("recomputed")
    driver.click("inspectButton")
    click_label(driver, "Versions")
    driver.wait()
    click_label(driver, "Restore")
    driver.frame("confirmation")
    click_label(driver, "Yes")
    driver.wait()
    restored = Store().get(original["id"])
    if (restored["program"] != original["record"]["program"]
            or restored["values"] != original["record"]["values"]
            or restored["results"] != original["record"]["results"]
            or restored["revision"] <= edited["revision"]):
        raise ValueError("restoring version 1 did not recover its ports, inputs and outputs")
    driver.frame("restored")
    return {"edited": edited, "restored": restored, "selected_model": "disabled"}



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, required=True, help="independent printing edit.json")
    parser.add_argument("--applied", type=Path, help="replay an applied extension in a new disabled-model process")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--ui", type=Path, default=Path("/usr/share/neinos-kern/ui"))
    args = parser.parse_args()
    args.evidence.mkdir(exist_ok=False, mode=0o700)
    prior = json.loads(args.prior.read_text())
    sys.path.insert(0, str(args.ui.resolve(strict=True)))
    import launch
    from store import Store

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication([sys.argv[0]])
    engine, bridge = launch.load(app)
    driver = Driver(engine.rootObjects()[0], bridge, args.evidence)
    data = {"prompt": PROMPT, "architecture": os.uname().machine, "qt_version": qVersion(),
            "id": prior["id"], "before_revision": prior["revision"], "status": "failed"}
    try:
        driver.frame("home")
        driver.click("manageRoute")
        driver.wait()
        driver.click("objective_" + prior["id"])
        driver.wait()
        if args.applied:
            data.update(replay(driver, json.loads(args.applied.read_text()), prior), status="passed")
            return
        old = bridge.record
        if old != prior["record"]:
            raise ValueError("the saved input to the extension trial has changed")
        driver.click("inspectButton")
        click_label(driver, "Extend…")
        driver.click("extensionRequest")
        driver.paste(PROMPT)
        driver.frame("request")
        start = time.monotonic()
        driver.click("previewExtension")
        driver.wait()
        data["elapsed_s"] = round(time.monotonic() - start, 3)
        candidate = bridge.record
        data["preview"] = candidate
        if Store().get(prior["id"]) != old:
            raise ValueError("the preview modified the persisted capability")
        if candidate.get("preview") != "extension":
            raise ValueError("model did not produce an extension preview")
        # A long-form preview can leave the inspection pane open.
        if driver.item("inspectButton").property("text") == "Workspace":
            driver.click("inspectButton")
        driver.frame("preview")
        field = identities(candidate["program"]["fields"])["shifts"]
        output = identities(candidate["program"]["outputs"])["weekly usable impressions"]
        if candidate["values"][field] != 3 or candidate["results"][output] != int(prior["rendered"]) * 3:
            raise ValueError("the proposed default or output disagrees with the independent oracle")
        if any(candidate["values"].get(key) != value for key, value in old["values"].items()):
            raise ValueError("existing inputs changed")
        if any(candidate["results"].get(key) != value for key, value in old["results"].items()):
            raise ValueError("existing outputs changed")
        driver.click("saveButton")
        driver.wait()
        driver.frame("applied")
        saved = Store().get(prior["id"])
        if (saved != bridge.record or saved["capability"]["version"] != old["capability"]["version"] + 1
                or saved["revision"] <= old["revision"] or saved["results"][output] != int(prior["rendered"]) * 3):
            raise ValueError("Apply extension did not publish the reviewed capability")
        data.update(status="passed", saved=saved)
    except Exception as exc:
        data["reason"] = str(exc)
        raise
    finally:
        write_new(args.evidence / "extension.json", data)
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    main()
