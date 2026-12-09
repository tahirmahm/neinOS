"""Native review regression with an intentionally incorrect synthesis fixture.

This test checks the human review and persistence boundary. Real-model
accuracy must be measured independently against held-out prompts.
"""
import os
import tempfile
from unittest.mock import patch

from native_workspace import click, find, load, QGuiApplication, QTest, Qt, store, wait


def main():
    program = {
        "version": 1, "title": "Shipment due",
        "fields": [{"id": "pallets", "label": "Pallets", "kind": "number", "default": 25},
                   {"id": "per", "label": "Units per pallet", "kind": "number", "default": 8},
                   {"id": "held", "label": "Held units", "kind": "number", "default": 24}],
        "outputs": [{"id": "raw", "label": "Units due", "op": "multiply", "args": ["pallets", "per"]}],
    }
    extension = {"fields": [], "outputs": [
        {"id": "due", "label": "Units due less held", "op": "subtract", "args": ["raw", "held"]}
    ]}
    with tempfile.TemporaryDirectory() as state:
        os.environ["XDG_DATA_HOME"] = state
        app = QGuiApplication([])
        engine, bridge = load(app)
        window = engine.rootObjects()[0]
        root = window.contentItem()
        wait(app, window.isExposed, "native surface")
        with patch("synthesis.synthesize", return_value=program):
            bridge.generate("Count shippable units after removing held units")
            wait(app, lambda: bridge.page == "workspace" and not bridge.working, "draft")

        assert not store().list(), "Generating a draft must not install it."
        output = find(root, "expected_raw")
        output.setProperty("text", "176")
        assert find(root, "comparison_raw").property("text") == "Differs from expected result"
        field = find(root, "workspaceInput_pallets")
        field.forceActiveFocus()
        QTest.keyClick(window, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClick(window, Qt.Key_3)
        click(window, find(root, "applyButton"))
        wait(app, lambda: not bridge.working and bridge.record["values"]["pallets"] == 3, "trial edit")
        assert not store().list()
        click(window, find(root, "saveButton"))
        wait(app, lambda: bridge.record.get("id") and not bridge.working, "explicit save")
        key = bridge.record["id"]
        assert store().get(key)["results"] == {"raw": 24}

        with patch("synthesis.synthesize_patch", return_value=extension):
            bridge.extend("Also report a shippable count that subtracts the held units.")
            wait(app, lambda: bridge.record.get("preview") == "extension" and not bridge.working, "extension review")
        assert store().get(key)["revision"] == 1
        assert bridge.record["results"]["due"] == 0
        click(window, find(root, "saveButton"))
        wait(app, lambda: bridge.record.get("id") == key and bridge.record["revision"] == 2, "fenced patch")
        assert bridge.record["values"]["pallets"] == 3
        bridge.history()
        wait(app, lambda: len(bridge.versions) == 2, "immutable versions")
        assert [r["revision"] for r in bridge.receipts] == [2, 1]
        assert len(bridge.receipts[0]["sha256"]) == 64
        bridge.rollback(1)
        wait(app, lambda: bridge.record["revision"] == 3 and not bridge.working, "rollback")
        assert store().get(key)["results"] == {"raw": 24}
        window.close()
        print("PASS mismatch shown, unsaved trials, explicit save, reviewed patch, retained values and rollback")


if __name__ == "__main__":
    main()
