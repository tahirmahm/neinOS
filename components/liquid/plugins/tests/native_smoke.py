#!/usr/bin/env python3
"""Exercise the Plugin Manager in a disposable native display session with a real daemon."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PySide6.QtCore import QObject, QPointF, QUrl, Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))
from launch import PluginManager, example_manifest  # noqa: E402
from manifest import EXAMPLE_ID, load_manifest  # noqa: E402
from neinos_ipc import RequestError, call  # noqa: E402


def wait_for(predicate, message):
    until = time.monotonic() + 8
    while time.monotonic() < until:
        if predicate():
            return
        QTest.qWait(20)
    raise AssertionError(message)


def expect_denied(code, method, params):
    try:
        call(method, params, timeout=2)
    except RequestError as error:
        assert error.code == code, (error.code, code)
    else:
        raise AssertionError(f"Expected a denied {method} request")


def run(daemon_binary, captures):
    app = QGuiApplication(["neinos-plugin-verify"])
    app.setApplicationName("Plugins")
    app.setDesktopFileName("org.neinos.Plugins")
    app.setWindowIcon(QIcon(str(APP_DIR.parent / "design/icons/mark-dark.svg")))
    if captures:
        captures.mkdir(parents=True, exist_ok=True)
    checks = []

    def pass_check(name):
        checks.append(name)

    with tempfile.TemporaryDirectory(prefix="neinos-fabric-ui-") as data:
        os.environ["XDG_DATA_HOME"] = data
        # Keep the display socket, which lives at this session path. The harness must be run
        # in a private test session so the real desktop broker is never managed by this test.
        endpoint = Path(os.environ["XDG_RUNTIME_DIR"]) / "neinos/core.sock"
        assert not endpoint.exists(), "Use a fresh disposable XDG_RUNTIME_DIR"
        manifest = load_manifest(example_manifest())
        daemon = subprocess.Popen([daemon_binary], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        try:
            wait_for(lambda: endpoint.is_socket() or daemon.poll() is not None, "Missing Core socket")
            assert daemon.poll() is None, "Core failed to start"
            manager = PluginManager()
            engine = QQmlApplicationEngine()
            engine.rootContext().setContextProperty("plugins", manager)
            engine.load(QUrl.fromLocalFile(str(APP_DIR / "Plugins.qml")))
            window, = engine.rootObjects()
            wait_for(lambda: manager.view["online"] and not manager.view["busy"], "Catalog did not load")
            wait_for(window.isExposed, "Window never became visible")

            def widget(name):
                item = window.findChild(QQuickItem, name)
                assert item is not None, name
                return item

            def click(name):
                item = widget(name)
                assert item.isVisible() and item.isEnabled(), (name, manager.view)
                # Transparent ScrollView clipping can leave an item visible to QML but out of
                # pointer reach. Its keyboard focus handler scrolls it into view by design.
                if name in {"installButton", "activateButton", "suspendButton", "revokeButton",
                            "removeButton", "inputText", "runButton", "copyButton"}:
                    item.forceActiveFocus(Qt.FocusReason.TabFocusReason)
                    QTest.qWait(20)
                point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
                assert 0 < point.x() < window.width() and 0 < point.y() < window.height(), (name, point)
                QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
                QTest.qWait(45)

            def state(expected):
                wait_for(lambda: not manager.view["busy"] and manager.view["plugin"].get("state", "") == expected,
                         f"Expected {expected}, saw {manager.view}")

            def capture(filename):
                if captures:
                    QTest.qWait(170)
                    subprocess.run(["grim", str(captures / filename)], check=True, timeout=3)

            def refresh():
                click("refreshButton")
                wait_for(lambda: not manager.view["busy"], "Refresh stuck")

            click("exampleButton")
            state("preview")
            assert not call("plugins.list", {})["plugins"]
            capture("plugin-permission-review.png")
            pass_check("pointer preview of canonical manifest leaves catalog unchanged")

            click("installButton")
            state("inactive")
            assert call("plugins.list", {})["plugins"][0]["state"] == "inactive"
            args = {"id": EXAMPLE_ID, "text": "  Sprint  III\n notes. "}
            expect_denied("plugin_inactive", "plugins.invoke", args)
            pass_check("GUI installation is inactive and Core refuses to run it")

            button = widget("activateButton")
            button.forceActiveFocus(Qt.FocusReason.TabFocusReason)
            QTest.keyClick(window, Qt.Key.Key_Space)
            state("active")
            pass_check("keyboard activation authorizes the reviewed plugin")

            click("inputText")
            typed = "  Sprint   III  notes.  "
            app.clipboard().setText(typed)
            QTest.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
            wait_for(lambda: widget("inputText").property("text") == typed, "Input did not receive pasted text")
            click("runButton")
            wait_for(lambda: manager.view["output"].get("text") == "Sprint III notes.", "Wrong normalization")
            capture("plugin-run-result.png")
            pass_check("keyboard paste and GUI Run produce a real result through Core")
            click("copyButton")
            assert app.clipboard().text() == "Sprint III notes."
            pass_check("copy returns the exact displayed result")

            click("suspendButton")
            state("inactive")
            expect_denied("plugin_inactive", "plugins.invoke", args)
            pass_check("suspension prevents direct invocation")

            click("revokeButton")
            capture("plugin-revocation-review.png")
            click("confirmButton")
            state("revoked")
            expect_denied("plugin_revoked", "plugins.activate", {"id": EXAMPLE_ID})
            expect_denied("plugin_revoked", "plugins.invoke", args)
            pass_check("confirmed revocation blocks both invocation and reactivation")

            click("removeButton")
            click("confirmButton")
            state("")
            assert not call("plugins.list", {})["plugins"]
            pass_check("confirmed removal deletes the catalog entry")

            imported = Path(data) / "word-count.json"
            manifest.update(id="org.neinos.document-word-count", operation="word_count")
            imported.write_text(json.dumps(manifest), encoding="utf-8")
            chooser = window.findChild(QObject, "fileChooser")
            assert chooser.setProperty("currentFolder", QUrl.fromLocalFile(str(imported.parent)))
            click("importButton")
            wait_for(lambda: chooser.property("visible"), "Import dialog did not open")
            capture("plugin-file-import.png")
            file_list = widget("fileDialogListView")
            children = file_list.property("contentItem").childItems

            def selected_row():
                return next((row for row in children() if row.property("fileName") == imported.name), None)

            wait_for(selected_row, "Manifest did not appear in the file chooser")
            row = selected_row()
            point = row.mapToScene(QPointF(row.width() / 2, row.height() / 2)).toPoint()
            QTest.mouseDClick(row.window(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
            state("preview")
            click("installButton")
            state("inactive")
            click("activateButton")
            state("active")
            assert call("plugins.invoke", {"id": manifest["id"], "text": "three words here"})["output"] == {
                "kind": "statistics", "words": 3, "lines": 1, "bytes": 16,
            }
            pass_check("selected local word-count declaration installs and runs a second compiled operation")

            rejected = Path(data) / "unsupported-scope.json"
            manifest["network_scopes"] = ["https://example.test"]
            rejected.write_text(json.dumps(manifest), encoding="utf-8")
            manager.reviewFile(QUrl.fromLocalFile(str(rejected)))
            assert manager.view["kind"] == "error" and manager.view["plugin"]["state"] == "active"
            expect_denied("unsupported_plugin_scope", "plugins.install", {"manifest": manifest})
            pass_check("manager and daemon reject ambient authority declarations")

            daemon.terminate()
            daemon.wait(timeout=5)
            refresh()
            assert not manager.view["online"] and manager.view["kind"] == "error"
            assert not widget("suspendButton").isEnabled()
            capture("plugin-service-unavailable.png")
            pass_check("disconnected service disables mutation and offers refresh")
            daemon.stderr.close()
            daemon = subprocess.Popen([daemon_binary], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

            def restarted():
                try:
                    return call("plugins.list", {}, timeout=0.1)["plugins"][0]["state"] == "active"
                except OSError:
                    return False

            wait_for(restarted, "Plugin was not persisted across daemon restart")
            refresh()
            assert manager.view["online"] and manager.view["plugin"]["state"] == "active"
            pass_check("plugin activation persists across daemon restart and refresh reconnects")
            manager.close()
            window.close()
        finally:
            if daemon.poll() is None:
                daemon.terminate()
                daemon.wait(timeout=5)
            daemon.stderr.close()
    print(json.dumps({"platform": app.platformName(), "checks": checks}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemon", type=Path, required=True)
    parser.add_argument("--captures", type=Path)
    flags = parser.parse_args()
    run(flags.daemon.resolve(strict=True), flags.captures)
