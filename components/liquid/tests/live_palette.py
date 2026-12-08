"""Exercise the actual QML window against the integrated neinOS daemon."""
import argparse
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time

from PySide6.QtCore import QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from palette import ASSETS, Palette


def wait_until(check, description, milliseconds=5000):
    deadline = time.monotonic() + milliseconds / 1000
    while not check() and time.monotonic() < deadline:
        QTest.qWait(20)
    if not check():
        raise AssertionError(f"Timed out waiting for {description}")


def click(window, name):
    items = [window.contentItem()]
    while items:
        item = items.pop()
        if item.objectName() == name:
            break
        items.extend(item.childItems())
    else:
        raise AssertionError(f"UI item missing: {name}")
    assert item.isVisible() and item.isEnabled(), f"UI item unavailable: {name}"
    center = QPointF(item.width() / 2, item.height() / 2)
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     item.mapToScene(center).toPoint())
    QTest.qWait(30)


def type_word(window, value):
    for char in value:
        QTest.keyClick(window, ord(char.upper()))
    QTest.qWait(30)


def capture(window, directory, name):
    QTest.qWait(150)
    assert window.grabWindow().save(str(directory / name), "PNG"), name


def exercise(directory):
    app = QGuiApplication([])
    app.setOrganizationName("neinOS live verification")
    app.setApplicationName("Palette")
    controller = Palette()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("controller", controller)
    engine.load(QUrl.fromLocalFile(str(ASSETS / "Palette.qml")))
    assert len(engine.rootObjects()) == 1
    window = engine.rootObjects()[0]
    assert isinstance(window, QQuickWindow)
    assert QTest.qWaitForWindowExposed(window, 2500)

    click(window, "tab-files")
    click(window, "prompt")
    type_word(window, "genesis")
    click(window, "send-prompt")
    wait_until(lambda: not controller.busy, "file results")
    assert len(controller.rows) == 1, (controller.status, controller.rows)
    assert "release-notes.txt" in controller.rows[0]["title"], controller.rows
    assert "native palette" in controller.rows[0]["detail"], controller.rows
    capture(window, directory, "palette-files.png")
    print("PASS  Native Files tab retrieved the indexed sample through real IPC")

    click(window, "tab-agents")
    click(window, "workflow-input")
    type_word(window, "genesis")
    click(window, "run-workflow")
    wait_until(lambda: not controller.busy, "workflow submission")
    assert controller.job, controller.status
    saved_id = controller.job
    check_workflow(window, controller, saved_id)
    capture(window, directory, "palette-agents.png")
    print(f"PASS  Native Agents tab submitted task {saved_id} and checked success")

    click(window, "replay")
    wait_until(lambda: not controller.busy, "workflow replay")
    replayed_id = controller.job
    assert replayed_id and saved_id != replayed_id, (saved_id, replayed_id)
    check_workflow(window, controller, replayed_id)
    capture(window, directory, "palette-replay.png")
    print(f"PASS  Native Agents tab replayed task {saved_id} as task {replayed_id}")
    window.close()


def check_workflow(window, controller, task_id):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        click(window, "check-status")
        wait_until(lambda: not controller.busy, "workflow status")
        assert controller.rows, controller.status
        if controller.rows[0]["title"] == f"Task {task_id} · succeeded":
            assert "Step 1 · succeeded" in controller.rows[0]["detail"], controller.rows
            return
        QTest.qWait(50)
    raise AssertionError(controller.rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemon", required=True, type=Path)
    parser.add_argument("--capture-directory", required=True, type=Path)
    args = parser.parse_args()
    args.capture_directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="neinos-palette-") as temp:
        base = Path(temp)
        for name in ("runtime", "data", "config", "docs"):
            (base / name).mkdir(mode=0o700)
        (base / "docs" / "release-notes.txt").write_text(
            "Genesis alpha verifies the native palette and offline search.\n", encoding="utf-8"
        )
        os.environ.update({
            "XDG_RUNTIME_DIR": str(base / "runtime"),
            "XDG_DATA_HOME": str(base / "data"),
            "XDG_CONFIG_HOME": str(base / "config"),
            "NEINOS_INDEX_ROOTS": str(base / "docs"),
        })
        with open(args.capture_directory / "palette-daemon.log", "w", encoding="utf-8") as log:
            daemon = subprocess.Popen([str(args.daemon.resolve())], stdout=log, stderr=log)
            try:
                socket = base / "runtime" / "neinos" / "core.sock"
                deadline = time.monotonic() + 10
                while not socket.exists() and daemon.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.02)
                assert socket.exists(), f"Daemon did not start, see {log.name}"
                exercise(args.capture_directory)
            finally:
                daemon.terminate()
                try:
                    daemon.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    daemon.kill()
                    daemon.wait()


if __name__ == "__main__":
    main()
