"""Exercise Searchlight against an isolated real Objective store, without inference.

Run from source using the guest PySide6 runtime. Optionally pass a directory
to capture the actual client windows. The input program is a test fixture.
"""
import os
from pathlib import Path
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from launch import load, store


def wait(app, check, what):
    end = time.monotonic() + 10
    while time.monotonic() < end:
        app.processEvents()
        if check():
            return
        QTest.qWait(15)
    raise AssertionError("Timed out waiting for " + what)


def find(item, name):
    if item.objectName() == name:
        return item
    for child in item.childItems():
        result = find(child, name)
        if result is not None:
            return result
    return None


def click(window, item):
    assert item is not None and item.isVisible() and item.isEnabled()
    center = QPointF(item.width() / 2, item.height() / 2)
    QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, item.mapToScene(center).toPoint())


def main(capture):
    if capture:
        capture.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as state:
        os.environ["XDG_DATA_HOME"] = state
        app = QGuiApplication([])
        engine, bridge = load(app)
        window = engine.rootObjects()[0]
        assert isinstance(window, QQuickWindow)
        root = window.contentItem()
        wait(app, lambda: find(root, "commandInput") and window.isExposed(), "command")
        if capture:
            assert window.grabWindow().save(str(capture / "command.png"))
        click(window, find(root, "createRoute"))
        wait(app, lambda: find(root, "workspaceRequest") is not None, "create page")
        QTest.keyClick(window, Qt.Key_Escape)
        wait(app, lambda: find(root, "manageRoute") is not None, "command")

        program = {
            "version": 1, "title": "Kiln batches",
            "fields": [{"id": "trays", "label": "Trays", "kind": "number", "default": 4},
                       {"id": "pieces", "label": "Pieces per tray", "kind": "number", "default": 6}],
            "outputs": [{"id": "total", "label": "Pieces per firing", "op": "multiply", "args": ["trays", "pieces"]}],
        }
        record = store().create("Count pieces ready for a firing", program)
        click(window, find(root, "manageRoute"))
        name = "objective_" + record["id"]
        wait(app, lambda: find(root, name) is not None and not bridge.working, "saved objective")
        click(window, find(root, name))
        wait(app, lambda: find(root, "workspaceInput_trays") is not None, "native field")
        assert find(root, "workspaceResult_total").property("text") == "24"
        field = find(root, "workspaceInput_trays")
        field.forceActiveFocus()
        QTest.keyClick(window, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClick(window, Qt.Key_7)
        wait(app, lambda: find(root, "applyButton").isEnabled(), "field edit")
        click(window, find(root, "applyButton"))
        wait(app, lambda: bridge.record["revision"] == 2, "committed edit")
        assert store().get(record["id"])["results"] == {"total": 42}
        assert find(root, "workspaceResult_total").property("text") == "42"
        if capture:
            QTest.qWait(40)
            assert window.grabWindow().save(str(capture / "workspace.png"))
        QTest.keyClick(window, Qt.Key_Escape)
        wait(app, lambda: find(root, name) is not None and not bridge.working, "library")
        click(window, find(root, "modelsRoute"))
        wait(app, lambda: bridge.page == "models" and not bridge.working, "model manager")
        assert not bridge.error, bridge.error
        assert bridge.models["models"], "Model catalog unavailable"
        if capture:
            QTest.qWait(40)
            assert window.grabWindow().save(str(capture / "models.png"))
        window.close()
        print("PASS native Searchlight navigation, persisted bindings, isolated recalculation and model catalog")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
