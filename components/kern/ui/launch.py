#!/usr/bin/env python3
"""Native Searchlight and deterministic Objective workspace host."""
import argparse
import logging
import os
from pathlib import Path
import sys
import threading

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))


def icon_directory():
    installed = Path("/usr/share/neinos-sprint3/design/icons")
    source = HERE.parents[1] / "liquid/design/icons"
    return source if source.is_dir() else installed


def store():
    from store import Store
    return Store()


def manager():
    from models import ModelManager
    return ModelManager()


class Searchlight(QObject):
    changed = Signal()
    pageChanged = Signal()
    recordChanged = Signal()
    objectsChanged = Signal()
    modelsChanged = Signal()
    finished = Signal(str, object, str)
    downloadProgress = Signal(int)

    def __init__(self):
        super().__init__()
        self._page = "command"
        self._request = ""
        self._busy = ""
        self._progress = 0
        self._error = ""
        self._record = {}
        self._objects = []
        self._models = {}
        self._cancel = threading.Event()
        self.finished.connect(self._finish)
        self.downloadProgress.connect(self._download_progress)

    @Property(str, notify=pageChanged)
    def page(self):
        return self._page

    @Property(str, notify=changed)
    def request(self):
        return self._request

    @Property(str, notify=changed)
    def working(self):
        return self._busy

    @Property(int, notify=changed)
    def progress(self):
        return self._progress

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Property("QVariantMap", notify=recordChanged)
    def record(self):
        return self._record

    @Property("QVariantList", notify=objectsChanged)
    def objects(self):
        return self._objects

    @Property("QVariantMap", notify=modelsChanged)
    def models(self):
        return self._models

    @Property(str, constant=True)
    def iconPath(self):
        return QUrl.fromLocalFile(str(icon_directory()) + "/").toString()

    def _show(self, page):
        self._error = ""
        self._page = page
        self.pageChanged.emit()
        self.changed.emit()

    def _work(self, action, fn):
        if self._busy:
            return
        self._cancel.clear()
        self._busy = action
        self._progress = 0
        self._error = ""
        self.changed.emit()

        def run():
            try:
                result = fn()
            except Exception as exc:
                logging.exception("Searchlight %s failed", action)
                self.finished.emit(action, None, str(exc)[:800] or "The operation failed. Try again.")
                return
            self.finished.emit(action, result, "")

        threading.Thread(target=run, daemon=True, name="kern-" + action).start()

    @Slot(str, object, str)
    def _finish(self, action, result, error):
        self._busy = ""
        if error:
            self._error = error
        elif action in {"generate", "open", "update", "compose"}:
            self._record = result
            self.recordChanged.emit()
            if action != "update":
                self._show("workspace")
        elif action == "objects":
            self._objects = result
            self.objectsChanged.emit()
        elif action in {"models", "install", "select", "disable", "remove"}:
            self._models = result
            self.modelsChanged.emit()
        self.changed.emit()

    @Slot(int)
    def _download_progress(self, value):
        if self._busy == "install":
            self._progress = min(100, max(0, value))
            self.changed.emit()

    @Slot(str)
    def go(self, page):
        if self._busy or page not in {"command", "create", "objects", "models"}:
            return
        self._show(page)
        if page == "objects":
            self._work("objects", lambda: store().list())
        elif page == "models":
            self._work("models", lambda: manager().status())

    @Slot(str)
    def prepare(self, prompt):
        if not self._busy:
            self._request = prompt
            self._show("create")

    @Slot(str)
    def generate(self, prompt):
        prompt = prompt.strip()
        if not prompt or self._busy:
            return
        self._request = prompt

        def generate_objective():
            from synthesis import synthesize
            program = synthesize(prompt)
            return store().create(prompt, program)

        self._work("generate", generate_objective)

    @Slot(str)
    def open(self, identifier):
        self._work("open", lambda: store().get(identifier))

    @Slot("QVariantMap")
    def update(self, values):
        if self._page != "workspace" or self._busy or not self._record:
            return
        identifier, revision = self._record["id"], self._record["revision"]
        self._work("update", lambda: store().update(identifier, values, revision))

    @Slot(str, "QVariantList")
    def compose(self, title, identifiers):
        if title.strip() and len(identifiers) >= 2:
            self._work("compose", lambda: store().compose(title.strip(), identifiers))

    @Slot()
    def files(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path.home()))):
            self._error = "Files could not open your home folder. Check the default file manager."
            self.changed.emit()

    @Slot(str, str, QUrl)
    def modelAction(self, action, identifier, source):
        if action not in {"install", "select", "disable", "remove"} or self._page != "models":
            return

        def apply():
            m = manager()
            if action == "install":
                if not source.isEmpty() and not source.isLocalFile():
                    raise ValueError("Choose a local GGUF file.")
                m.install(identifier, source.toLocalFile() or None,
                          progress=self.downloadProgress.emit, cancelled=self._cancel.is_set)
            elif action == "disable":
                m.disable()
            elif action == "select":
                m.select(identifier)
            else:
                m.remove(identifier)
            return m.status()

        self._work(action, apply)

    @Slot()
    def cancelDownload(self):
        self._cancel.set()


def load(app, initial="command"):
    engine = QQmlApplicationEngine()
    bridge = Searchlight()
    bridge.setParent(engine)
    engine.rootContext().setContextProperty("kern", bridge)
    engine.load(QUrl.fromLocalFile(str(HERE / "Searchlight.qml")))
    if not engine.rootObjects():
        raise RuntimeError("Searchlight could not load its native interface.")
    if initial != "command":
        QTimer.singleShot(0, lambda: bridge.go(initial))
    return engine, bridge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("view", nargs="?", choices=("command", "objects", "models"), default="command")
    args = parser.parse_args()
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("KERN Command")
    app.setDesktopFileName("org.neinos.Searchlight")
    engine, bridge = load(app, args.view)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
