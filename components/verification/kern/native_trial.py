#!/usr/bin/env python3
"""Drive the installed Searchlight Qt controls and save their unmodified native window captures."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

from PySide6.QtCore import QPointF, Qt, qVersion
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtTest import QTest

from acceptance import FAMILIES, challenge, identities, inspect_record, write_new


def walk(item):
    yield item
    for child in item.childItems():
        yield from walk(child)


class Driver:
    def __init__(self, window, bridge, evidence):
        self.window, self.bridge, self.directory = window, bridge, evidence

    def item(self, name):
        for item in walk(self.window.contentItem()):
            if item.objectName() == name and item.isVisible():
                return item
        raise RuntimeError(f"visible control {name!r} missing on {self.bridge.page}")

    def click(self, name):
        item = self.item(name)
        if not item.isEnabled():
            raise RuntimeError(f"control {name!r} is disabled")
        center = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        if not (0 <= center.x() < self.window.width() and 0 <= center.y() < self.window.height()):
            raise RuntimeError(f"{name!r} lies outside the window")
        QTest.mouseClick(self.window, Qt.LeftButton, Qt.NoModifier, center)
        QTest.qWait(90)

    def paste(self, text):
        QGuiApplication.clipboard().setText(text)
        QTest.keyClick(self.window, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClick(self.window, Qt.Key_V, Qt.ControlModifier)
        QTest.qWait(40)

    def wait(self):
        deadline = time.monotonic() + 390
        while self.bridge.working and time.monotonic() < deadline:
            QGuiApplication.processEvents()
            # Release the Python GIL between frames so the real synthesis thread
            # can hash the model, launch its child and exchange results normally.
            time.sleep(0.02)
        if self.bridge.error or self.bridge.working:
            self.frame("error")
            raise RuntimeError(self.bridge.error or "native workspace timed out")

    def frame(self, name):
        QTest.qWait(120)
        path = self.directory / f"{name}.png"
        if path.exists() or not self.window.grabWindow().save(str(path)):
            raise RuntimeError(f"could not save fresh frame: {path}")

    def displayed(self, case, state):
        record = self.bridge.record
        expected = inspect_record(case, record, state)
        result_id = identities(record["program"]["outputs"])[case["output"].casefold()]
        visible = self.item("workspaceResult_" + result_id).property("text")
        if float(visible) != expected:
            raise ValueError(f"rendered result {visible!r} disagrees with saved record")
        return {"id": record["id"], "revision": record["revision"], "rendered": visible, "record": record}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("home", "generate", "edit"))
    parser.add_argument("--ui", type=Path, default=Path("/usr/share/neinos-kern/ui"))
    parser.add_argument("--evidence", type=Path, required=True, help="new directory for each process")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--family", choices=FAMILIES, default="printing")
    parser.add_argument("--generated", type=Path, help="generate.json from previous process; required for edit")
    args = parser.parse_args()
    args.evidence.mkdir(mode=0o700, exist_ok=False)
    sys.path.insert(0, str(args.ui.resolve(strict=True)))
    import launch

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("KERN Command")
    engine, bridge = launch.load(app)
    window = engine.rootObjects()[0]
    assert isinstance(window, QQuickWindow)
    d = Driver(window, bridge, args.evidence)
    base = {"qt_version": qVersion(), "platform": app.platformName(),
            "renderer_env": os.environ.get("QT_QUICK_BACKEND"), "architecture": os.uname().machine}
    try:
        d.frame("command")
        if args.phase == "home":
            d.click("createRoute")
            if bridge.page != "create":
                raise RuntimeError("Create route did not open")
            d.frame("create")
            write_new(args.evidence / "home.json", base)
            return
        if args.phase == "generate":
            case = challenge(args.family, args.seed)
            from store import Store
            baseline_ids = {row["id"] for row in Store().list()}
            d.click("commandInput")
            d.paste(case["prompt"])
            QTest.keyClick(window, Qt.Key_Return)
            QTest.qWait(120)
            d.frame("request")
            if d.item("workspaceRequest").property("text") != case["prompt"]:
                raise RuntimeError("the editable request changed")
            started = time.monotonic()
            d.click("generateButton")
            d.wait()
            d.frame("generated")
            if bridge.record.get("preview") and {row["id"] for row in Store().list()} != baseline_ids:
                raise RuntimeError("an unreviewed candidate was saved")
            observation = {**base, "case": case, "elapsed_s": round(time.monotonic() - started, 3)}
            try:
                record = d.displayed(case, "original")
            except (KeyError, ValueError, RuntimeError) as exc:
                write_new(args.evidence / "failed.json", {**observation, "reason": str(exc),
                                                          "record": bridge.record})
                raise
            if bridge.record.get("preview"):
                d.click("saveButton")
                d.wait()
                d.frame("saved")
                record = d.displayed(case, "original")
                if not record["id"] or record["id"] in baseline_ids:
                    raise RuntimeError("Save did not create a new Objective")
            write_new(args.evidence / "generate.json", {**observation, **record})
            return
        if not args.generated:
            parser.error("--generated is required for edit")
        prior = json.loads(args.generated.read_text())
        case = prior["case"]
        from models import ModelManager
        if ModelManager().selected() != "disabled":
            raise ValueError("disable synthesis before the independent edit process")
        d.click("manageRoute")
        d.wait()
        d.click("objective_" + prior["id"])
        d.wait()
        previous = d.displayed(case, "original")
        if previous["revision"] != prior["revision"] or previous["record"]["program"] != prior["record"]["program"]:
            raise ValueError("source revision or program changed across processes")
        fields = identities(previous["record"]["program"]["fields"])
        for label, value in case["edited"].items():
            control = "workspaceInput_" + fields[label.casefold()]
            d.click(control)
            if type(value) is not bool:
                d.paste(str(value))
        d.click("applyButton")
        d.wait()
        d.frame("updated")
        changed = d.displayed(case, "edited")
        if changed["revision"] <= prior["revision"] or changed["id"] != prior["id"]:
            raise RuntimeError("edit did not update the existing Objective")
        write_new(args.evidence / "edit.json", {**base, **changed})
    finally:
        engine.deleteLater()
        from PySide6.QtCore import QCoreApplication, QEvent
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    main()
