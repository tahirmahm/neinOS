"""Trusted deterministic desktop search; queries and model output are never commands."""
from configparser import ConfigParser, Error as ConfigError
from pathlib import Path
import shutil
import logging
import sys
import threading

from PySide6.QtCore import QObject, Property, QProcess, QTimer, Signal, Slot

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "liquid/workflows"
SIBLING = SOURCE if SOURCE.is_dir() else Path("/usr/share/neinos-sprint3/workflows")
sys.path.append(str(SIBLING))
from local_rpc import LocalRpc
from calculator import inline_answer
from PySide6.QtGui import QGuiApplication

# Only these section identifiers are passed to Settings.
SECTIONS = {
    "appearance": "Appearance · wallpaper, theme, dark mode",
    "display": "Displays · resolution and scale",
    "sound": "Sound · volume and outputs",
    "network": "Network · connectivity",
    "about": "About neinOS · system information",
}
APPS = {
    "files": ("Files", "folders documents thunar"),
    "browser": ("Browser", "firefox web internet"),
    "terminal": ("Terminal", "console foot"),
    "editor": ("Text editor", "mousepad notes"),
    "settings": ("Settings", "preferences system"),
    "workflows": ("Workflows", "automation recipes"),
}


def system_applications():
    """Index the launchable entries installed in trusted system application directories."""
    entries = {}
    if not shutil.which("gio"):
        return entries
    for root in (Path("/usr/local/share/applications"), Path("/usr/share/applications")):
        for path in sorted(root.glob("*.desktop")):
            if path.name.startswith("-"):
                continue
            try:
                parser = ConfigParser(interpolation=None, strict=False)
                with path.open(encoding="utf-8") as stream:
                    parser.read_string(stream.read(65536))
                entry = parser["Desktop Entry"]
                if entry.get("Type") != "Application" or not entry.get("Exec"):
                    continue
                if any(entry.getboolean(key, fallback=False) for key in ("NoDisplay", "Hidden", "Terminal")):
                    continue
                if entry.get("TryExec") and not shutil.which(entry["TryExec"]):
                    continue
                title = entry["Name"]
                entries[str(path)] = (title, entry.get("GenericName", "") + " " + entry.get("Keywords", ""))
            except (OSError, KeyError, ValueError, UnicodeError, ConfigError):
                continue
    return entries


def fixed_launch(command):
    started, _ = QProcess.startDetached(command[0], command[1:])
    if not started:
        raise ValueError(f"{command[0]} could not start. Check the installed desktop packages.")


class LocalSearch(QObject):
    changed = Signal()
    navigate = Signal(str)
    openObjective = Signal(str)
    metadataReady = Signal(str, object, object)
    failed = Signal(str)
    launched = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.rpc = LocalRpc(self)
        self.system_apps = None
        self.scanning = False
        self.metadataReady.connect(self._receive_metadata)
        self._answer = {}
        self._query = ""
        self._rows = []
        self._file_note = ""
        self._files_only = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(160)
        self.timer.timeout.connect(self._query_files)

    @Property("QVariantMap", notify=changed)
    def answer(self):
        return self._answer

    @Slot()
    def copyAnswer(self):
        if "value" in self._answer:
            QGuiApplication.clipboard().setText(self._answer["value"])

    @Property("QVariantList", notify=changed)
    def rows(self):
        return self._rows

    @Property(str, notify=changed)
    def fileNote(self):
        return self._file_note

    @Slot(str, bool)
    def search(self, text, files_only):
        self.rpc.discard()
        self.timer.stop()
        self._query = text.strip()[:400]
        self._rows = []
        self._file_note = ""
        self._files_only = files_only
        self._answer = {} if files_only else inline_answer(text)
        if self._query and not self._answer:
            if not files_only:
                query = self._query.casefold()
                for key, (title, terms) in APPS.items():
                    if query in (title + " " + terms).casefold():
                        self._add("app", key, title, "Application")
                for key, label in SECTIONS.items():
                    if query in label.casefold():
                        self._add("setting", key, label.split(" · ")[0], "Settings")
                for key, label in (("models", "Synthesis models"), ("objects", "Saved objectives")):
                    if query in label.casefold():
                        self._add("page", key, label, "Searchlight")
            self.timer.start()
        self.changed.emit()

    def _add(self, kind, key, title, detail):
        if len(self._rows) < 30:
            self._rows.append({"kind": kind, "key": key, "title": title, "detail": detail})

    def _query_metadata(self):
        if self.scanning or self._answer or self._files_only or not self._query:
            return
        self.scanning = True
        query = self._query
        apps = self.system_apps

        def read():
            installed = system_applications() if apps is None else apps
            try:
                from store import Store
                lookup = query.encode("utf-8")[:128].decode("utf-8", errors="ignore")
                objectives = Store().search(lookup, limit=8)
            except Exception:
                logging.exception("Could not read the Objective index")
                objectives = []
            self.metadataReady.emit(query, installed, objectives)

        threading.Thread(target=read, daemon=True, name="kern-local-search").start()

    @Slot(str, object, object)
    def _receive_metadata(self, query, installed, objectives):
        self.scanning = False
        self.system_apps = installed
        if self._answer or self._files_only or not self._query:
            return
        if query != self._query:
            self._query_metadata()
            return
        for record in objectives:
            self._add("objective", record["id"], record["title"], "Saved workspace")
        for key, (title, terms) in installed.items():
            if query.casefold() in (title + " " + terms).casefold():
                self._add("desktop", key, title, "Installed application")
        self.changed.emit()

    def _query_files(self):
        self._query_metadata()
        self.rpc.invoke("memory.search", {"query": self._query, "limit": 8},
                        self._got_files, self._unavailable)

    def _got_files(self, payload):
        for hit in payload.get("hits", []):
            path = hit.get("path") if isinstance(hit, dict) else None
            if isinstance(path, str) and Path(path).is_absolute():
                self._add("file", path, Path(path).name, str(hit.get("snippet", path)))
        self._file_note = "" if any(row["kind"] == "file" for row in self._rows) else "No matching files in your authorized project."
        self.changed.emit()

    def _unavailable(self, reason):
        self._file_note = "Project search is unavailable. Check your project in Intelligence."
        self.changed.emit()

    @Slot(int)
    def activate(self, index):
        if index < 0 or index >= len(self._rows):
            return
        row = self._rows[index]
        kind, key = row["kind"], row["key"]
        try:
            if kind == "objective":
                self.openObjective.emit(key)
                return
            if kind == "page":
                self.navigate.emit(key)
                return
            if kind == "file":
                # A scope may have changed since the result became visible.
                def reveal(result):
                    if any(isinstance(hit, dict) and hit.get("path") == key for hit in result.get("hits", [])):
                        try:
                            fixed_launch(["thunar", "--select", key])
                            self.launched.emit()
                        except ValueError as exc:
                            self.failed.emit(str(exc))
                    else:
                        self.failed.emit("This file is no longer available in the authorized project.")
                self.rpc.discard()
                self.rpc.invoke("memory.search", {"query": self._query, "limit": 8}, reveal, self._unavailable)
                return
            if kind == "setting" and key in SECTIONS:
                fixed_launch(["neinos-system", "settings", key])
            elif kind == "app" and key in APPS:
                fixed_launch(["neinos-shell", "open", key])
            elif kind == "desktop" and key in (self.system_apps or {}):
                fixed_launch(["gio", "launch", key])
            else:
                return
            self.launched.emit()
        except ValueError as exc:
            self.failed.emit(str(exc))
