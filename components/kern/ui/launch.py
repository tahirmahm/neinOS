#!/usr/bin/env python3
"""Native Searchlight and deterministic Objective workspace host."""
import argparse
import logging
import os
from pathlib import Path
import sys
import threading
import time

from local_search import LocalSearch
from mission_monitor import MissionMonitor
from surface_material import SurfaceMaterial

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


def preview(prompt, program, values=None):
    """Run a real isolated draft. No Objective or model-authored code is installed."""
    from sandbox import run
    initial = {field["id"]: field["default"] for field in program["fields"]}
    if values:
        initial.update(values)
    results = run(program, initial)
    return {"id": "", "revision": 0, "prompt": prompt, "program": program,
            "values": initial, "results": results, "preview": "new",
            "trace": {"recomputed": list(results), "reused": []}, "provenance": {"sources": []}}


class Searchlight(QObject):
    changed = Signal()
    pageChanged = Signal()
    recordChanged = Signal()
    objectsChanged = Signal()
    modelsChanged = Signal()
    finished = Signal(str, object, str)
    downloadProgress = Signal(int)
    synthesisUpdate = Signal(object)
    synthesisChanged = Signal()

    def __init__(self):
        super().__init__()
        self._mission = MissionMonitor(self)
        self._mission.openObjective.connect(self.open)
        self.pageChanged.connect(lambda: self._mission.watch(self._page))
        self._search = LocalSearch(self)
        self._search.navigate.connect(self.go)
        self._search.openObjective.connect(self.open)
        self._search.failed.connect(self._search_error)
        self._page = "command"
        self._request = ""
        self._busy = ""
        self._progress = 0
        self._synthesis = {}
        self._started = 0.0
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self.synthesisChanged)
        self.synthesisUpdate.connect(self._receive_synthesis)
        self._error = ""
        self._record = {}
        self._before_patch = {}
        self._versions = []
        self._receipts = []
        self._sources = []
        self._maintenance = {}
        self._objects = []
        self._models = {}
        self._cancel = threading.Event()
        self.finished.connect(self._finish)
        self.downloadProgress.connect(self._download_progress)

    @Property(QObject, constant=True)
    def mission(self):
        return self._mission

    @Property(QObject, constant=True)
    def search(self):
        return self._search

    @Slot(str)
    def _search_error(self, message):
        self._error = message
        self.changed.emit()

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

    @Slot(object)
    def _receive_synthesis(self, update):
        if self._busy in {"generate", "patch"} and not self._cancel.is_set():
            self._synthesis = update
            self.synthesisChanged.emit()

    @Property(str, notify=synthesisChanged)
    def synthesisStage(self):
        if self._cancel.is_set():
            return "Cancelling synthesis…"
        phases = {"verifying": "Verifying model integrity…", "loading": "Loading the local model…",
                  "submitted": "Waiting for the local model…", "remote": "Waiting for the remote provider…",
                  "prefill": "Processing the prompt…", "generating": "Generating the response…",
                  "checking": "Checking the response…"}
        return phases.get(self._synthesis.get("phase"), "Preparing synthesis…")

    @Property(str, notify=synthesisChanged)
    def synthesisDetails(self):
        if self._busy not in {"generate", "patch"}:
            return ""
        elapsed = int(time.monotonic() - self._started)
        parts = [f"{elapsed // 60}:{elapsed % 60:02d} elapsed"]
        if self._synthesis.get("attempt"):
            parts.append(f"Attempt {self._synthesis['attempt']} of 2")
        if "prompt_processed" in self._synthesis:
            parts.append(f"{self._synthesis['prompt_processed']} prefill tokens")
        if "predicted_tokens" in self._synthesis:
            parts.append(f"{self._synthesis['predicted_tokens']} tokens emitted")
        elif "content_chunks" in self._synthesis:
            parts.append(f"{self._synthesis['content_chunks']} text chunks")
        return "  ·  ".join(parts)

    @Property(bool, notify=synthesisChanged)
    def cancelling(self):
        return self._cancel.is_set()

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Property("QVariantMap", notify=recordChanged)
    def record(self):
        return self._record

    @Property("QVariantList", notify=changed)
    def versions(self):
        return self._versions

    @Property("QVariantList", notify=changed)
    def receipts(self):
        return self._receipts

    @Property("QVariantList", notify=changed)
    def sources(self):
        return self._sources

    @Property("QVariantMap", notify=changed)
    def maintenance(self):
        return self._maintenance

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
        self._search.search("", False)
        self._page = page
        self.pageChanged.emit()
        self.changed.emit()

    def _work(self, action, fn):
        if self._busy:
            return
        self._cancel.clear()
        self._busy = action
        self._synthesis = {}
        self._started = time.monotonic()
        if action in {"generate", "patch"}:
            self._clock.start()
        self.synthesisChanged.emit()
        self._progress = 0
        self._error = ""
        self.changed.emit()

        def run():
            try:
                result = fn()
            except Exception as exc:
                if action not in {"generate", "patch"}:
                    logging.exception("Searchlight %s failed", action)
                self.finished.emit(action, None, str(exc)[:800] or "The operation failed. Try again.")
                return
            self.finished.emit(action, result, "")

        threading.Thread(target=run, daemon=True, name="kern-" + action).start()

    @Slot(str, object, str)
    def _finish(self, action, result, error):
        if action in {"generate", "patch"} and self._cancel.is_set():
            error = "Model synthesis cancelled."
        self._clock.stop()
        self._synthesis = {}
        self._busy = ""
        self.synthesisChanged.emit()
        if error:
            self._error = error
        elif action in {"generate", "open", "update", "compose", "save", "patch", "rollback", "applyPatch"}:
            self._record = result
            self._receipts = []
            if action != "update":
                self._versions = []
                self._sources = []
                self._maintenance = {}
            self.recordChanged.emit()
            if action != "update":
                self._show("workspace")
        elif action == "versions":
            self._versions, self._receipts = result
        elif action == "sources":
            self._sources = result
        elif action == "maintenance":
            self._maintenance = result or {}
        elif action == "objects":
            self._objects = result
            self.objectsChanged.emit()
        elif action in {"models", "install", "select", "disable", "remove", "configureRemote", "forgetRemote"}:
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
        if self._busy or page not in {"command", "create", "objects", "models", "mission"}:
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
    @Slot(str, bool)
    def generate(self, prompt, collections=False):
        prompt = prompt.strip()
        if not prompt or self._busy:
            return
        self._request = prompt

        def generate_objective():
            from synthesis import synthesize
            program = synthesize(prompt, cancelled=self._cancel.is_set, collections=collections or None,
                                 progress=self.synthesisUpdate.emit)
            return preview(prompt, program)

        self._work("generate", generate_objective)

    @Slot(str)
    def open(self, identifier):
        self._work("open", lambda: store().get(identifier))

    @Slot("QVariantMap")
    def update(self, values):
        if self._page != "workspace" or self._busy or not self._record:
            return
        record = self._record
        if record.get("preview"):
            def run_trial():
                updated = preview(record["prompt"], record["program"], {**record["values"], **values})
                return {**record, "values": updated["values"], "results": updated["results"]}
            self._work("update", run_trial)
            return
        identifier, revision = record["id"], record["revision"]
        self._work("update", lambda: store().update(identifier, values, revision))

    @Slot()
    def save(self):
        record = self._record
        if record.get("preview") == "new":
            self._work("save", lambda: store().create(record["prompt"], record["program"], record["values"]))
        elif record.get("preview") == "extension":
            base = self._before_patch
            self._work("applyPatch", lambda: store().apply_patch(base["id"], record["patch"], base["revision"], record["values"]))

    @Slot(str)
    def extend(self, prompt):
        record = self._record
        if not record.get("id") or not prompt.strip() or self._busy:
            return
        self._before_patch = record

        def generate_patch():
            from synthesis import synthesize_patch
            from engine import additions
            patch = synthesize_patch(prompt, record["program"], cancelled=self._cancel.is_set,
                                     progress=self.synthesisUpdate.emit)
            program = additions(record["program"], patch)
            trial = preview(record["prompt"], program, record["values"])
            return {**trial, "preview": "extension", "patch": patch, "revision": record["revision"]}

        self._work("patch", generate_patch)

    @Slot()
    def discard(self):
        if self._busy:
            return
        if self._record.get("preview") == "extension":
            self._record = self._before_patch
            self.recordChanged.emit()
            self._show("workspace")
        elif self._record.get("preview") == "new":
            self._record = {}
            self._show("create")

    @Slot()
    def history(self):
        owner = self._record["id"]

        def read():
            database = store()
            return database.versions(owner), database.revision_receipts(owner)

        self._work("versions", read)

    @Slot(int)
    def rollback(self, version):
        record = self._record
        self._work("rollback", lambda: store().rollback(record["id"], version, record["revision"]))

    @Slot()
    def listSources(self):
        self._work("objects", lambda: store().list())

    @Slot("QVariantList")
    def loadSources(self, ids):
        def read():
            db = store()
            return [db.get(key) for key in ids]
        self._work("sources", read)

    @Slot(str, "QVariantList", "QVariantList")
    def compose(self, title, identifiers, links):
        if title.strip() and len(identifiers) >= 2:
            self._work("compose", lambda: store().compose(title.strip(), identifiers, links or None))

    @Slot(str, "QVariantMap")
    def maintain(self, action, options):
        record = self._record
        if not record.get("id"):
            return

        def apply():
            from maintenance import Maintenance
            m = Maintenance()
            key = record["id"]
            if action == "authorize":
                m.authorize(key, options["field"], options["source"], options["sourceKey"],
                            target_revision=record["revision"], source_revision=options["sourceRevision"],
                            max_runs=16, ttl_seconds=86400, min_interval=2,
                            deadline_seconds=options.get("deadlineSeconds") or None,
                            max_age_seconds=options.get("maxAgeSeconds") or None,
                            priority=options.get("priority", 0))
            elif action == "suspend":
                m.suspend(key)
            elif action == "revoke":
                m.revoke(key)
            elif action != "status":
                raise ValueError("Unknown maintenance operation")
            return m.status(key)
        self._work("maintenance", apply)

    @Slot()
    def files(self):
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path.home()))):
            self._error = "Files could not open your home folder. Check the default file manager."
            self.changed.emit()

    @Slot(str, str, QUrl)
    def modelAction(self, action, identifier, source):
        if action not in {"install", "select", "disable", "remove", "forgetRemote"} or self._page != "models":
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
            elif action == "forgetRemote":
                m.forget_remote()
            else:
                m.remove(identifier)
            return m.status()

        self._work(action, apply)

    @Slot(str, str, str)
    def configureRemote(self, endpoint, model, token):
        if self._page != "models" or self._busy:
            return

        def apply():
            m = manager()
            m.configure_remote(endpoint.strip(), model.strip(), token)
            return m.status()

        self._work("configureRemote", apply)

    @Slot()
    def cancelOperation(self):
        self._cancel.set()
        self.synthesisChanged.emit()


def load(app, initial="command"):
    shell_source = Path(__file__).resolve().parent / "../../liquid/shell"
    sys.path.insert(0, str(shell_source if shell_source.is_dir() else Path("/usr/share/neinos-shell")))
    from window_grid import WindowGrid
    engine = QQmlApplicationEngine()
    engine.window_grid = WindowGrid(engine)
    engine.rootContext().setContextProperty("windowGrid", engine.window_grid)
    bridge = Searchlight()
    bridge.setParent(engine)
    bridge.surface_material = SurfaceMaterial(bridge)
    engine.rootContext().setContextProperty("surfaceMaterial", bridge.surface_material)
    engine.rootContext().setContextProperty("kern", bridge)
    engine.load(QUrl.fromLocalFile(str(HERE / "Searchlight.qml")))
    if not engine.rootObjects():
        raise RuntimeError("Searchlight could not load its native interface.")
    if initial != "command":
        QTimer.singleShot(0, lambda: bridge.go(initial))
    return engine, bridge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("view", nargs="?", choices=("command", "objects", "models", "mission"), default="command")
    args = parser.parse_args()
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("Searchlight")
    app.setDesktopFileName("org.neinos.Searchlight")
    engine, bridge = load(app, args.view)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
