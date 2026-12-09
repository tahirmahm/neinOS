"""Refresh a single UI snapshot while Mission Control is visible."""
import logging
import threading
from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot


class MissionMonitor(QObject):
    changed = Signal()
    finished = Signal(object, str)
    openObjective = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self._source = None
        self._snapshot = {}
        self._error = ""
        self._busy = False
        self._target = ""
        self._timer = QTimer(self)
        self._timer.setInterval(5000)
        self._timer.timeout.connect(self.refresh)
        self.finished.connect(self._finish)

    @Property("QVariantMap", notify=changed)
    def snapshot(self):
        return self._snapshot

    @Property(str, notify=changed)
    def error(self):
        return self._error

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(str, notify=changed)
    def target(self):
        return self._target

    def watch(self, page):
        if page == "mission":
            self._target = ""
            self._timer.start()
            self.refresh()
        else:
            self._timer.stop()
            if page != "workspace":
                self._target = ""

    @Slot(str)
    def inspect(self, identifier):
        if self._timer.isActive() and identifier:
            self._target = identifier
            self.openObjective.emit(identifier)

    @Slot()
    def refresh(self):
        if self._busy or not self._timer.isActive():
            return
        self._busy = True
        self.changed.emit()

        def run():
            try:
                from mission import MissionSource
                if self._source is None:
                    self._source = MissionSource()
                result = self._source.snapshot()
            except Exception:
                logging.exception("Could not read the Mission Control snapshot")
                self.finished.emit(None, "The Objective journal could not be read. Refresh to try again.")
            else:
                self.finished.emit(result, "")

        threading.Thread(target=run, daemon=True, name="kern-mission-snapshot").start()

    @Slot(object, str)
    def _finish(self, snapshot, error):
        self._busy = False
        self._error = error
        if snapshot is not None:
            self._snapshot = snapshot
        self.changed.emit()
