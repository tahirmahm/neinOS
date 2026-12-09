#!/usr/bin/env python3
"""Exercise native Workflows through Qt input events and a disposable real daemon."""

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication, QKeyEvent
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest


COMPONENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(COMPONENT))
from launch import Workspace  # noqa: E402


def until(check, label, timeout=8000):
    start = time.monotonic()
    while (time.monotonic() - start) * 1000 < timeout:
        QTest.qWait(40)
        if check():
            return
    raise AssertionError(f"Timed out: {label}")


def find_item(window, name):
    remaining = [window.contentItem()]
    while remaining:
        current = remaining.pop(0)
        if current.objectName() == name:
            return current
        remaining.extend(current.childItems())
    raise AssertionError(f"Native control unavailable: {name}")


def click(window, name):
    target = find_item(window, name)
    QTest.qWait(90)
    assert target.isVisible() and target.isEnabled(), (name, target.isVisible(), target.isEnabled())
    point = target.mapToScene(QPointF(target.width() / 2, target.height() / 2))
    scroller = find_item(window, "workspace-scroll")
    scroll_area = scroller.property("contentItem")
    scroll_position = scroller.mapToScene(QPointF(0, 0))
    if scroll_position.x() < point.x() and not scroll_position.y() + 8 <= point.y() <= scroll_position.y() + scroller.height() - 8:
        scroll_area.setProperty("contentY", max(0, scroll_area.property("contentY") + point.y() - scroll_position.y() - scroller.height() / 2))
        QTest.qWait(90)
        point = target.mapToScene(QPointF(target.width() / 2, target.height() / 2))
    assert 0 < point.x() < window.width() and 0 < point.y() < window.height(), (name, point)
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(round(point.x()), round(point.y())))
    QTest.qWait(180)


def type_text(window, name, value):
    click(window, name)
    target = find_item(window, name)
    assert target.hasActiveFocus(), name
    QTest.keyClick(window, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    for char in value:
        for kind in (QKeyEvent.Type.KeyPress, QKeyEvent.Type.KeyRelease):
            event = QKeyEvent(kind, ord(char.upper()), Qt.KeyboardModifier.NoModifier, char)
            QGuiApplication.sendEvent(window, event)
    assert target.property("text") == value


def capture(window, path):
    QTest.qWait(220)
    frame = window.grabWindow()
    assert not frame.isNull()
    assert frame.save(str(path)), path
    print(f"Captured {frame.width()}×{frame.height()} {path.name}")


def report_journey(workspace, window, project, captures, model):
    click(window, "saved-workflows-tab")
    click(window, "new-library-item")
    click(window, "report-recipe")
    type_text(window, "workflow-name", "Release report")
    type_text(window, "report-objective", "Read both release.txt and cutoff.txt before drafting. "
              "Report the approved button color and deployment time. Cite both filenames.")
    type_text(window, "report-filename", "review-report.md")
    click(window, "save-workflow")
    click(window, "run-workflow")
    target = project / "review-report.md"
    if not model:
        until(lambda: "Set up a local model" in workspace.view["message"], "missing model explained in the workflow UI")
        assert not target.exists()
        print("PASS report workflow offers a setup path when inference is unavailable")
        return

    until(lambda: workspace.view["runDraft"].get("body"), "real model produced a draft", timeout=55000)
    draft = workspace.view["runDraft"]
    assert {"release.txt", "cutoff.txt"}.issubset(draft["sources"]), draft
    assert all((project / source).resolve().parent == project for source in draft["sources"]), draft
    assert "green" in draft["body"].casefold() and "09:30" in draft["body"], draft
    assert not target.exists()
    capture(window, captures / "report-review.png")
    click(window, "cancel-run")
    until(lambda: workspace.view["runLabel"] == "Cancelled", "draft revoked through native Cancel run")
    assert not workspace.view["runDraft"] and not target.exists()
    click(window, "run-workflow")
    until(lambda: workspace.view["runDraft"].get("body"), "real model produced a fresh draft", timeout=55000)
    reviewed = workspace.view["runDraft"]["body"]
    click(window, "run-draft-approve")
    until(lambda: workspace.view["runLabel"] == "Completed", "authorized model report completed")
    assert target.read_text() == reviewed
    print("PASS native saved report runs a real model, shows actual sources, cancels and approves exact output")


def run(daemon, captures, model):
    app = QGuiApplication([sys.argv[0]])
    app.setDesktopFileName("org.neinos.Workflows")
    with tempfile.TemporaryDirectory(prefix="neinos-workspace-qa-") as temporary:
        base = Path(temporary)
        runtime = Path(os.environ["XDG_RUNTIME_DIR"])
        socket = runtime / "neinos/core.sock"
        assert not socket.exists(), "Use a private Wayland runtime for this test"
        project = base / "project"
        project.mkdir(mode=0o700)
        (project / "brief.txt").write_text("Project ledger for the community studio.\n")
        (project / "release.txt").write_text("Approved release button color: green.\n")
        (project / "cutoff.txt").write_text("Deployment begins at 09:30 UTC.\n")
        numbers = project / "amounts.txt"
        numbers.write_text("4\n5\n")
        os.environ.update(
            XDG_DATA_HOME=str(base / "data"), XDG_CONFIG_HOME=str(base / "config"),
            NEINOS_PROJECT_ROOT=str(project), NEINOS_INDEX_ROOTS=str(project),
            NEINOS_INFERENCE_MODE="local" if model else "disabled",
        )
        if model:
            os.environ["NEINOS_MODEL"] = model
        with subprocess.Popen([str(daemon)], env=os.environ.copy()) as service:
            try:
                until(socket.is_socket, "real daemon socket")
                workspace = Workspace()
                engine = QQmlApplicationEngine()
                workspace.setParent(engine)
                engine.rootContext().setContextProperty("controller", workspace)
                engine.load(QUrl.fromLocalFile(str(COMPONENT / "Workspace.qml")))
                assert engine.rootObjects(), "Native QML failed to load"
                window = engine.rootObjects()[0]
                assert isinstance(window, QQuickWindow)
                until(window.isExposed, "native window")
                click(window, "new-library-item")
                type_text(window, "workflow-name", "Project inventory")
                type_text(window, "step-query-0", "ledger")
                capture(window, captures / "workflow-editor.png")
                click(window, "save-workflow")
                assert workspace.view["workflows"][0]["steps"][0]["query"] == "ledger"
                workflow_key = workspace.view["workflows"][0]["id"]
                click(window, "run-workflow")
                until(lambda: workspace.view["runLabel"] == "Completed", "offline search completed")
                assert "found 1 matching file" in workspace.view["runLog"][0], workspace.view
                click(window, "current-matches")
                until(lambda: workspace.view["matches"], "live match list")
                assert workspace.view["matches"][0]["paths"] == [str(project / "brief.txt")]
                capture(window, captures / "workflow-results.png")
                click(window, "replay-workflow")
                until(lambda: len(workspace.view["runs"]) == 2 and workspace.view["runLabel"] == "Completed", "offline replay")
                print("PASS native saved search, authorized match list, run history and deterministic replay")

                click(window, "live-projects-tab")
                click(window, "new-library-item")
                type_text(window, "project-name", "Studio budget")
                type_text(window, "project-brief", "brief.txt")
                type_text(window, "project-amounts", "amounts.txt")
                click(window, "save-live-project")
                until(lambda: workspace.view["projects"] and workspace.view["projects"][0]["registered"],
                      "server persisted project intent")
                click(window, "repair-live-project")
                until(lambda: workspace.view["projectInfo"].get("hasRun"), "first project repair")
                type_text(window, "live-project-output", "studio-report.txt")
                click(window, "preview-live-project")
                until(lambda: "Total: 9" in workspace.view["projectDraft"].get("body", ""), "first preview")
                numbers.write_text("4\n25\n")
                click(window, "project-draft-approve")
                until(lambda: "inputs changed" in workspace.view["message"], "stale draft rejected")
                assert not (project / "studio-report.txt").exists()
                click(window, "repair-live-project")
                until(lambda: "1 source file changed. Kept 2 results" in workspace.view["projectInfo"]["summary"],
                      "changed source repaired selectively")
                click(window, "preview-live-project")
                until(lambda: "Total: 29" in workspace.view["projectDraft"].get("body", ""), "fresh output preview")
                capture(window, captures / "live-project-repair.png")
                click(window, "project-draft-approve")
                until(lambda: (project / "studio-report.txt").is_file(), "approved report published")
                content = (project / "studio-report.txt").read_text()
                assert content == "Project ledger for the community studio.\n\nTotal: 29", content
                assert numbers.read_text() == "4\n25\n"
                print("PASS native Delta Intent persistence, changed-source denial, selective reuse, verified new artifact")

                click(window, "saved-workflows-tab")
                click(window, "library-row-" + workflow_key)
                assert workspace.view["activeWorkflow"] == workflow_key
                assert len(workspace.view["runs"]) == 2
                print("PASS sidebar navigation restores the selected saved workflow and history")

                restarted = Workspace()
                assert len(restarted.view["workflows"]) == 1 and len(restarted.view["projects"]) == 1
                restarted.selectWorkflow(restarted.view["workflows"][0]["id"])
                assert len(restarted.view["runs"]) == 2
                restarted.shutdown()
                print("PASS reopened desktop library retains workflow definition, run history and Live Project")
                report_journey(workspace, window, project, captures, model)
                workspace.shutdown()
                window.close()
            finally:
                service.terminate()
                service.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemon", type=Path, required=True)
    parser.add_argument("--captures", type=Path, required=True)
    parser.add_argument("--model", help="Test a real local model already configured at loopback port 11434")
    args = parser.parse_args()
    args.captures.mkdir(parents=True, exist_ok=True)
    run(args.daemon.resolve(), args.captures.resolve(), args.model)


if __name__ == "__main__":
    main()
