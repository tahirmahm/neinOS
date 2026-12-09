#!/usr/bin/env python3
"""The native command workspace, scoped agent manager and model setup."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import stat
import struct
import subprocess
import sys
import threading
import uuid

from PySide6.QtCore import QFileSystemWatcher, QObject, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from model_setup import ModelSetup, SetupError, secure_fd

HERE = Path(__file__).resolve().parent
SOCKET_LIMIT = 65536
APPLICATIONS = (
    {"id": "files", "name": "Files", "icon": "files", "terms": "finder folders documents"},
    {"id": "browser", "name": "Browser", "icon": "browser", "terms": "firefox internet web"},
    {"id": "terminal", "name": "Terminal", "icon": "terminal", "terms": "foot console"},
    {"id": "editor", "name": "Text editor", "icon": "document", "terms": "mousepad notes"},
    {"id": "settings", "name": "Settings", "icon": "settings", "terms": "preferences control centre"},
)
STATES = {
    "running": "Working", "awaiting_approval": "Ready for review", "committing": "Saving",
    "succeeded": "Saved", "failed": "Failed", "cancelled": "Cancelled", "interrupted": "Interrupted",
    "uncertain": "Check output", "commit_uncertain": "Check output",
}
ACTIVE = {"running", "awaiting_approval", "committing"}
ERRORS = {
    "denied": "This action is outside the approved scope or the approval has expired.",
    "invalid_params": "Check the text and file name, then try again.",
    "inference_unavailable": "Connect a working model in Models, then try again.",
    "inference_configuration": "Check the selected provider in Models.",
    "inference_invalid_response": "The model returned an unusable response. Retry or select another model.",
    "busy": "The agent queue is full. Wait or cancel an active job.",
    "task_unavailable": "This agent or its draft is no longer available.",
    "source_changed": "The source documents changed. Run the agent again to review a fresh report.",
    "destination_conflict": "That file already exists. Run the agent again with a new file name.",
    "commit_uncertain": "Check the output folder before retrying. The save could not be confirmed.",
}


class RpcFailure(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def rpc(method, params):
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime or not Path(runtime).is_absolute():
        raise RpcFailure("core_unavailable")
    endpoint = Path(runtime) / "neinos" / "core.sock"
    request_id = uuid.uuid4().hex
    payload = json.dumps({"v": 1, "id": request_id, "method": method, "params": params}).encode() + b"\n"
    if len(payload) > SOCKET_LIMIT:
        raise RpcFailure("invalid_params")
    try:
        info = endpoint.parent.lstat()
        entry = endpoint.lstat()
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
                or not stat.S_ISSOCK(entry.st_mode) or entry.st_uid != os.getuid() or entry.st_mode & 0o077):
            raise RpcFailure("core_unavailable")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(62 if method == "inference.ask" else 8)
            client.connect(str(endpoint))
            _, uid, _ = struct.unpack("3i", client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != os.getuid():
                raise RpcFailure("core_unavailable")
            client.sendall(payload)
            with client.makefile("rb") as stream:
                frame = stream.readline(SOCKET_LIMIT + 1)
    except (OSError, ValueError) as error:
        raise RpcFailure("core_unavailable") from error
    if not frame.endswith(b"\n") or len(frame) > SOCKET_LIMIT:
        raise RpcFailure("core_unavailable")
    try:
        response = json.loads(frame)
    except (ValueError, RecursionError) as error:
        raise RpcFailure("core_unavailable") from error
    if not isinstance(response, dict) or response.get("v") != 1 or response.get("id") != request_id:
        raise RpcFailure("core_unavailable")
    if isinstance(response.get("error"), dict):
        raise RpcFailure(response["error"].get("code", "unknown"))
    result = response.get("result")
    if not isinstance(result, dict):
        raise RpcFailure("core_unavailable")
    return result


def preference_path():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "neinos-shell" / "settings.json"


def preferences():
    path = preference_path()
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(values, dict):
            return {}
        return {
            "scheme": values.get("scheme", "system"),
            "reducedMotion": values.get("reducedMotion") is True,
        }
    except (OSError, ValueError):
        return {}


def requested_file(title):
    name = title.strip()
    if not name or name.startswith(".") or any(
        character in "/\\" or ord(character) < 32 or ord(character) == 127 for character in name
    ):
        raise SetupError("Enter a file name without slashes or hidden-file markers.")
    if not name.endswith(".txt"):
        name += ".txt"
    if len(name.encode()) > 120:
        raise SetupError("Use a shorter report file name.")
    return name


def operating_state(row):
    state = str(row.get("state", ""))
    return {
        "key": str(row.get("id", "")), "name": str(row.get("output") or "Report"),
        "state": STATES.get(state, "Unavailable"), "current": state,
    }


class Intelligence(QObject):
    changed = Signal()
    appearanceChanged = Signal()
    completed = Signal(str, object, object)
    installationProgress = Signal(int)

    def __init__(self, mode):
        super().__init__()
        self.setup = ModelSetup()
        self._initial_view = mode
        self._mode = mode
        self._pending = {}
        self._status = ""
        self._status_kind = "info"
        self._jobs = []
        self._selected = ""
        self._detail = {}
        self._results = []
        self._models = {}
        self._prefs = preferences()
        self._progress = 0
        self._cancel_download = threading.Event()
        self.settings_watcher = QFileSystemWatcher(self)
        self.settings_watcher.directoryChanged.connect(self.update_appearance)
        self.settings_watcher.fileChanged.connect(self.update_appearance)
        self.update_appearance()
        self.completed.connect(self.finish)
        self.installationProgress.connect(self.set_progress)
        self.timer = QTimer(self)
        self.timer.setInterval(1400)
        self.timer.timeout.connect(self.refresh_agents)
        self.timer.start()
        self.refresh_models()
        self.refresh_agents()

    @Property(str, notify=changed)
    def view(self):
        return self._mode

    @Property(str, constant=True)
    def initialView(self):
        return self._initial_view

    @Property(str, notify=changed)
    def notice(self):
        return self._status

    @Property(str, notify=changed)
    def noticeKind(self):
        return self._status_kind

    @Property("QVariantList", constant=True)
    def applications(self):
        return list(APPLICATIONS)

    @Property("QVariantMap", notify=appearanceChanged)
    def appearance(self):
        return self._prefs

    @Slot()
    def update_appearance(self):
        path = preference_path()
        for directory in (path.parent.parent, path.parent):
            if directory.is_dir() and str(directory) not in self.settings_watcher.directories():
                self.settings_watcher.addPath(str(directory))
        if path.is_file() and str(path) not in self.settings_watcher.files():
            self.settings_watcher.addPath(str(path))
        values = preferences()
        if values != self._prefs:
            self._prefs = values
            self.appearanceChanged.emit()

    @Property("QVariantList", notify=changed)
    def results(self):
        return self._results

    @Property("QVariantList", notify=changed)
    def jobs(self):
        return self._jobs

    @Property(str, notify=changed)
    def selected(self):
        return self._selected

    @Property("QVariantMap", notify=changed)
    def detail(self):
        return self._detail

    @Property("QVariantMap", notify=changed)
    def models(self):
        return self._models

    @Property(bool, notify=changed)
    def commandBusy(self):
        return "command" in self._pending

    @Property(bool, notify=changed)
    def agentBusy(self):
        return "effect" in self._pending

    @Property(bool, notify=changed)
    def modelBusy(self):
        return "model" in self._pending

    @Property(bool, notify=changed)
    def installing(self):
        return "install" in self._pending

    @Property(int, notify=changed)
    def progress(self):
        return self._progress

    @Slot(int)
    def set_progress(self, progress):
        self._progress = progress
        self.changed.emit()

    def say(self, text, kind="info"):
        self._status = text
        self._status_kind = kind
        self.changed.emit()

    def invoke(self, key, work, callback, quiet=False):
        if key in self._pending:
            return
        self._pending[key] = (callback, quiet)
        self.changed.emit()

        def run():
            try:
                self.completed.emit(key, work(), None)
            except (RpcFailure, SetupError) as error:
                self.completed.emit(key, None, error)
            except (OSError, ValueError, subprocess.SubprocessError):
                self.completed.emit(key, None, SetupError("The operation could not complete. Try again."))

        threading.Thread(target=run, daemon=True).start()

    @Slot(str, object, object)
    def finish(self, key, value, error):
        callback, quiet = self._pending.pop(key, (None, True))
        if callback is not None and error is None:
            callback(value)
        elif error is not None and not quiet:
            if isinstance(error, RpcFailure):
                if error.code == "method_unavailable" and key == "effect" and not self._models.get("project"):
                    message = "Choose an authorized project folder in Models before starting a report."
                elif error.code == "method_unavailable":
                    message = "This feature is unavailable. Check model and project access in Models."
                elif error.code == "core_unavailable":
                    message = "The intelligence service is unavailable. Reopen this workspace or try again."
                else:
                    message = ERRORS.get(error.code, "The request could not be completed. Check the task and try again.")
            else:
                message = str(error)
            self.say(message, "error")
        self.changed.emit()

    @Slot(str)
    def show(self, mode):
        if mode not in ("command", "agents", "models") or self._mode == mode:
            return
        self._mode = mode
        self.say("")
        if mode == "models":
            self.refresh_models()
        elif mode == "agents":
            self.refresh_agents()

    @Slot(str)
    def openApp(self, app):
        if app not in {entry["id"] for entry in APPLICATIONS}:
            return

        def open_application():
            if app == "settings":
                subprocess.Popen(["neinos-system"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                return
            command = ["neinos-shell", "open", app]
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, timeout=5, check=False)
            if result.returncode:
                raise SetupError("The application could not open.")

        self.invoke("command", open_application, lambda _: self.say("Application opened.", "success"))

    @Slot(str)
    def search(self, text):
        if not text.strip():
            return
        self.say("Searching authorized files…", "busy")

        def found(response):
            self._results = [{"title": hit["path"], "body": hit.get("snippet", ""), "path": hit["path"]}
                             for hit in response.get("hits", []) if isinstance(hit, dict) and isinstance(hit.get("path"), str)]
            self.say(f"{len(self._results)} matching files" if self._results else "No matching files. Check project access in Models.")

        self.invoke("command", lambda: rpc("memory.search", {"query": text.strip(), "limit": 12}), found)

    @Slot(str)
    def ask(self, text):
        if not text.strip():
            return
        self.say("Waiting for the selected model…", "busy")

        def ask_model():
            self.setup.ensure_ready()
            return rpc("inference.ask", {"prompt": text.strip()})

        def response(result):
            self._results = [{"title": "Response", "body": result.get("text", ""), "path": ""}]
            self.say("")

        self.invoke("command", ask_model, response)

    @Slot(str)
    def openSearchResult(self, path):
        if any(result.get("path") == path for result in self._results) and Path(path).is_absolute():
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
                self.say("This file could not open.", "error")

    def refresh_agents(self):
        if self._mode != "agents":
            return

        def jobs(result):
            runs = [operating_state(row) for row in result.get("runs", []) if isinstance(row, dict)]
            self._jobs = runs
            if not self._selected and runs:
                self._selected = runs[0]["key"]
            self.refresh_detail()

        self.invoke("list", lambda: rpc("agents.list", {}), jobs, quiet=True)

    def refresh_detail(self):
        if not self._selected.isdecimal():
            return
        selected = self._selected

        def result(data):
            if self._selected != selected:
                return
            previous = self._detail.get("current")
            self._detail = operating_state(data) | {
                "draft": data.get("draft") or {}, "receipt": data.get("receipt") or {},
                "history": data.get("history") or {}, "reason": str(data.get("detail") or ""),
            }
            if previous != self._detail["current"] and self._status in ("Agent started.", "Preparing the model and project…"):
                self.say("")

        self.invoke("detail", lambda: rpc("agents.status", {"id": int(selected)}), result, quiet=True)

    @Slot(str)
    def select(self, key):
        if any(job["key"] == key for job in self._jobs):
            self._selected = key
            self._detail = {}
            self.say("")
            self.refresh_detail()

    @Slot(str, str)
    def startAgent(self, objective, title):
        objective = objective.strip()
        if not objective or len(objective.encode()) > 1024:
            self.say("Enter a short objective for the report.", "error")
            return
        try:
            output = requested_file(title)
        except SetupError as error:
            self.say(str(error), "error")
            return
        self.say("Preparing the model and project…", "busy")

        def start():
            self.setup.ensure_ready()
            return rpc("agents.start", {"objective": objective, "output": output})

        def started(result):
            self._mode = "agents"
            self._selected = str(result["id"])
            self._detail = {}
            self.say("Agent started.")
            self.refresh_agents()

        self.invoke("effect", start, started)

    @Slot()
    def cancelAgent(self):
        if not self._selected.isdecimal() or self._detail.get("current") not in ("running", "awaiting_approval"):
            return
        selected = int(self._selected)
        self.invoke("effect", lambda: rpc("agents.cancel", {"id": selected}), lambda _: self.effect_done("Agent cancelled."))

    @Slot()
    def approveAgent(self):
        draft = self._detail.get("draft", {})
        if not self._selected.isdecimal() or self._detail.get("current") != "awaiting_approval" or not draft.get("proposal"):
            return
        selected = int(self._selected)
        proposal = draft["proposal"]
        self.invoke("effect", lambda: rpc("agents.approve", {"id": selected, "proposal": proposal}),
                    lambda _: self.effect_done("Report saved to the project folder."))

    def effect_done(self, notice):
        self.say(notice, "success")
        self.refresh_agents()
        self.refresh_detail()

    @Slot()
    def openReport(self):
        receipt = self._detail.get("receipt", {})
        project = self._models.get("project")
        if not receipt or not project:
            return

        def verify():
            root = Path(project).resolve(strict=True)
            path = root / receipt["path"]
            if path.parent != root or path.is_symlink():
                raise SetupError("This report is outside the current project.")
            fd = secure_fd(path, os.O_RDONLY)
            with os.fdopen(fd, "rb") as stored:
                info = os.fstat(stored.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                    raise SetupError("The saved report is not an ordinary project file.")
                payload = stored.read(65537)
            if len(payload) > 65536 or hashlib.sha256(payload).hexdigest() != receipt.get("version"):
                raise SetupError("The report changed after publication. Open it from the project folder.")
            return str(path)

        self.invoke("command", verify, lambda path: QDesktopServices.openUrl(QUrl.fromLocalFile(path)))

    def refresh_models(self):
        self.invoke("configuration", self.setup.current, self.set_models, quiet=True)

    def set_models(self, state):
        self._models = state

    def model_action(self, notice, action, success):
        if self.modelBusy or self.installing:
            return
        self.say(notice, "busy")

        def work():
            action()
            return self.setup.current()

        def done(state):
            self.set_models(state)
            self.say(success, "success")

        self.invoke("model", work, done)

    @Slot(QUrl)
    def chooseProject(self, url):
        if url.isLocalFile():
            self.model_action("Checking project access…", lambda: self.setup.configure_project(url.toLocalFile()), "Project access configured.")

    @Slot()
    def createProject(self):
        self.model_action("Creating a private project…", self.setup.new_project, "Private project folder ready in Documents.")

    @Slot()
    def revokeProject(self):
        self.model_action("Removing project access…", self.setup.revoke_project, "Project access removed.")

    @Slot(QUrl)
    def importModel(self, url):
        if url.isLocalFile():
            self.install(url.toLocalFile())

    @Slot()
    def downloadModel(self):
        self.install(None)

    def install(self, path):
        if self.modelBusy or self.installing:
            return
        self._cancel_download = threading.Event()
        self._progress = 0
        self.say("Installing and verifying the model…", "busy")

        def work():
            self.setup.install(path, self.installationProgress.emit, self._cancel_download)
            return self.setup.current()

        def done(state):
            self.set_models(state)
            self.say("Model installed. Start it when you need intelligence.", "success")

        self.invoke("install", work, done)

    @Slot()
    def stopInstallation(self):
        self._cancel_download.set()

    @Slot()
    def activateModel(self):
        self.model_action("Starting the local model…", self.setup.activate, "Local model is ready.")

    @Slot()
    def disableModel(self):
        self.model_action("Disabling inference…", self.setup.stop, "Inference is disabled.")

    @Slot()
    def removeModel(self):
        self.model_action("Removing the installed model…", self.setup.remove, "Model removed.")

    @Slot(str)
    def connectModel(self, alias):
        self.model_action("Checking the local server…", lambda: self.setup.connect(alias.strip()), "Local server connected.")

    @Slot(str)
    def testModel(self, alias):
        self.model_action("Testing the local server…", lambda: self.setup.test_provider(alias.strip()), "The local server listed the selected model.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("view", nargs="?", choices=("command", "agents", "models"), default="command")
    options = parser.parse_args()
    application = QGuiApplication([sys.argv[0]])
    application.setApplicationName("neinOS Intelligence")
    application.setOrganizationName("neinOS")
    application.setDesktopFileName("org.neinos.Intelligence")
    mark = HERE.parent / "design" / "icons" / "mark-dark.svg"
    if mark.is_file():
        application.setWindowIcon(QIcon(str(mark)))
    bridge = Intelligence(options.view)
    application.aboutToQuit.connect(bridge.stopInstallation)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("intelligence", bridge)
    engine.load(QUrl.fromLocalFile(str(HERE / "Workspace.qml")))
    if not engine.rootObjects():
        return 1
    status = application.exec()
    del engine
    return status


if __name__ == "__main__":
    raise SystemExit(main())
