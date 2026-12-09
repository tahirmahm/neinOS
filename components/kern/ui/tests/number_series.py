"""Exercise real collection controls, a signed chart and stored results with inference disabled."""
import os
from pathlib import Path
import sys
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest

from native_workspace import click, find, load, store, wait


def main():
    with tempfile.TemporaryDirectory() as state:
        os.environ["XDG_DATA_HOME"] = state
        app = QGuiApplication([])
        data = {
            "version": 1, "title": "Session meters",
            "fields": [{"id": "readings", "label": "Readings", "kind": "number_list", "default": [-2, 4, 6]},
                       {"id": "factor", "label": "Factor", "kind": "number", "default": 2}],
            "outputs": [{"id": "series", "label": "Adjusted readings", "op": "scale", "args": ["readings", "factor"]},
                        {"id": "total", "label": "Total", "op": "sum", "args": ["series"]}],
        }
        saved = store().create("Scale the readings and show their total", data)
        engine, bridge = load(app)
        window = engine.rootObjects()[0]
        assert isinstance(window, QQuickWindow)
        root = window.contentItem()
        bridge.open(saved["id"])
        wait(app, lambda: find(root, "seriesInput_readings_0") is not None, "native series")
        assert find(root, "workspaceResult_series").property("text") == "-4, 8, 12"
        assert find(root, "workspaceResult_total").property("text") == "16"
        field = find(root, "seriesInput_readings_0")
        field.forceActiveFocus()
        QTest.keyClick(window, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClick(window, Qt.Key_3)
        click(window, find(root, "applyButton"))
        wait(app, lambda: bridge.record["revision"] == 2, "recalculated series")
        assert store().get(saved["id"])["results"] == {"series": [6, 8, 12], "total": 26}
        if len(sys.argv) > 1:
            QTest.qWait(120)
            assert window.grabWindow().save(str(Path(sys.argv[1])))
        click(window, find(root, "seriesAdd_readings"))
        wait(app, lambda: find(root, "seriesInput_readings_3") is not None, "add value")
        click(window, find(root, "applyButton"))
        wait(app, lambda: bridge.record["revision"] == 3, "saved added value")
        assert store().get(saved["id"])["values"]["readings"] == [3, 4, 6, 0]
        window.close()
        print("PASS native collection editor, signed chart, isolated recalculation and persisted list values")


if __name__ == "__main__":
    main()
