"""Keep content readable until the compositor confirms live backdrop filtering."""

import json
import os
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, Property, QProcess, QTimer, Signal


class SurfaceMaterial(QObject):
    changed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self._filtered = False
        self._probe = QProcess(self)
        self._probe.finished.connect(self._finish)
        # Labwc and headless rendering always use opaque content.
        if not os.environ.get("WAYFIRE_SOCKET"):
            return
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        self._settings = base / "neinos-shell"
        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(self._schedule)
        self._watcher.fileChanged.connect(self._schedule)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._refresh)
        self._schedule()

    @Property(bool, notify=changed)
    def filtered(self):
        return self._filtered

    def _set_filtered(self, value):
        if self._filtered != value:
            self._filtered = value
            self.changed.emit()

    def _schedule(self, *_):
        self._set_filtered(False)
        self._timer.start(250)

    def _refresh(self):
        watched = self._watcher.directories() + self._watcher.files()
        for path in (self._settings.parent, self._settings, self._settings / "settings.json"):
            if path.exists() and str(path) not in watched:
                self._watcher.addPath(str(path))
        if self._probe.state() != QProcess.NotRunning:
            self._timer.start(250)
            return
        self._probe.start("/usr/bin/neinos-materials", [])

    def _finish(self, code, status):
        try:
            raw = bytes(self._probe.readAllStandardOutput())
            active = json.loads(raw)["active"] if len(raw) <= 8192 else None
        except (ValueError, KeyError, TypeError):
            active = None
        self._set_filtered(code == 0 and status == QProcess.NormalExit and active in {"Frost", "Liquid"})
