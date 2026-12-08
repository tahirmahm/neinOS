"""Run a real model document report from the native palette and approve the draft."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
import time

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest

from live_palette import ASSETS, Palette, capture, click, wait_until


def enter(window, app, control, text):
    click(window, control)
    app.clipboard().setText(text)
    QTest.keyClick(window, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    QTest.qWait(20)


def exercise(project, screenshot_directory):
    app = QGuiApplication([])
    app.setOrganizationName("neinOS live verification")
    app.setApplicationName("Reports")
    controller = Palette()
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("controller", controller)
    engine.load(QUrl.fromLocalFile(str(ASSETS / "Palette.qml")))
    assert len(engine.rootObjects()) == 1
    window = engine.rootObjects()[0]
    assert isinstance(window, QQuickWindow)
    assert QTest.qWaitForWindowExposed(window, 2500)

    destination = project / "report.md"
    click(window, "tab-reports")
    enter(
        window, app, "report-objective",
        "Read both release.txt and cutoff.txt before drafting. "
        "Report the approved button color and deployment time. Cite both filenames.",
    )
    enter(window, app, "report-path", destination.name)
    click(window, "report-start")
    wait_until(lambda: not controller.busy, "agent submission")
    assert controller.report, controller.status
    assert not destination.exists()
    deadline = time.monotonic() + 85
    while time.monotonic() < deadline:
        click(window, "report-status")
        wait_until(lambda: not controller.busy, "agent status")
        assert controller.rows, controller.status
        if controller.draftPath:
            break
        assert controller.rows[0]["title"].endswith(" · running"), controller.rows
        QTest.qWait(300)
    assert controller.draftPath == destination.name, controller.rows
    draft = next(row["detail"] for row in controller.rows if row["title"].startswith("Proposed file"))
    assert "green" in draft.casefold() and "09:30" in draft, controller.rows
    assert not destination.exists()
    capture(window, screenshot_directory, "report-draft.png")

    click(window, "report-approve")
    capture(window, screenshot_directory, "report-confirmation.png")
    click(window, "cancel-approval")
    assert not destination.exists()
    click(window, "report-approve")
    click(window, "confirm-create-report")
    wait_until(lambda: not controller.busy, "approved file creation")
    assert destination.read_text(encoding="utf-8") == draft
    assert controller.rows[0]["title"].endswith(" · succeeded"), controller.rows
    capture(window, screenshot_directory, "report-created.png")
    print("PASS  Real model draft rendered with no file written before approval")
    print("PASS  Rejecting confirmation kept the project unchanged")
    print("PASS  Confirmed approval created exactly the displayed report")
    window.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemon", required=True, type=Path)
    parser.add_argument("--model", default="qwen2.5")
    parser.add_argument("--capture-directory", required=True, type=Path)
    args = parser.parse_args()
    args.capture_directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="neinos-report-") as directory:
        temp = Path(directory)
        for name in ("config", "data", "project", "runtime"):
            (temp / name).mkdir(mode=0o700)
        project = temp / "project"
        (project / "release.txt").write_text("Approved release button color: green.\n", encoding="utf-8")
        (project / "cutoff.txt").write_text("Deployment begins at 09:30 UTC.\n", encoding="utf-8")
        os.environ.update({
            "XDG_RUNTIME_DIR": str(temp / "runtime"),
            "XDG_CONFIG_HOME": str(temp / "config"),
            "XDG_DATA_HOME": str(temp / "data"),
        })
        environment = dict(
            os.environ,
            NEINOS_PROJECT_ROOT=str(project),
            NEINOS_INDEX_ROOTS=str(project),
            NEINOS_INFERENCE_MODE="local",
            NEINOS_MODEL=args.model,
        )
        with (args.capture_directory / "daemon.log").open("w", encoding="utf-8") as log:
            daemon = subprocess.Popen([str(args.daemon.resolve(strict=True))], env=environment, stdout=log, stderr=log)
            try:
                socket = temp / "runtime" / "neinos" / "core.sock"
                deadline = time.monotonic() + 10
                while not socket.exists() and daemon.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.02)
                assert socket.exists(), f"Daemon did not start, see {log.name}"
                exercise(project, args.capture_directory)
            finally:
                daemon.terminate()
                try:
                    daemon.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    daemon.kill()
                    daemon.wait()


if __name__ == "__main__":
    main()
