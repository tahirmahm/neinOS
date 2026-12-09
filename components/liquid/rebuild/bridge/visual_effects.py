"""Request a backdrop through the native compositor in an isolated visual trial."""

import ctypes
import json
import os
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal
import shiboken6


@lru_cache(maxsize=1)
def _library():
    path = os.environ.get("NEINOS_VISUAL_EFFECT_LIBRARY")
    if not path:
        return None
    try:
        library = ctypes.CDLL(path)
    except OSError:
        return None
    library.neinos_backdrop_available.argtypes = []
    library.neinos_backdrop_available.restype = ctypes.c_int
    library.neinos_backdrop_set.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    library.neinos_backdrop_set.restype = None
    return library


def available_profile():
    selected_effect = os.environ.get("NEINOS_VISUAL_EFFECT", "solid")
    library = _library()
    if selected_effect in {"frost", "liquid"} and library and library.neinos_backdrop_available():
        return selected_effect
    return "solid"


def _preferences_file():
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return config / "neinos-shell" / "settings.json"


def effective_profile():
    try:
        values = json.loads(_preferences_file().read_text(encoding="utf-8"))
        requested = values.get("appearance", "Auto")
    except (OSError, ValueError, AttributeError):
        requested = "Auto"
    profile = available_profile()
    return profile if requested in {"Auto", profile.title()} else "solid"


class WindowBackdrop(QObject):
    """Keep the registered native effect aligned with the window's geometry."""

    profileChanged = Signal(str)

    def __init__(self, window, role, radius):
        super().__init__(window)
        self.window = window
        self.radius = radius
        self.profile = "solid"
        self.window.setProperty("neinosSurfaceRole", role)
        self.window.setProperty("neinosRadius", radius)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        window.widthChanged.connect(self._queue_refresh)
        window.heightChanged.connect(self._queue_refresh)
        window.visibleChanged.connect(self._queue_refresh)
        settings_directory = _preferences_file().parent
        self.settings = QFileSystemWatcher(self)
        if settings_directory.is_dir():
            self.settings.addPath(str(settings_directory))
            self.settings.directoryChanged.connect(self._queue_refresh)
        self._queue_refresh()

    def _queue_refresh(self):
        self.timer.start(0)

    def refresh(self):
        current = effective_profile()
        library = _library()
        if library and (current != "solid" or self.profile != "solid"):
            address = shiboken6.getCppPointer(self.window)[0]
            library.neinos_backdrop_set(address, self.radius, current != "solid")
        if current != self.profile:
            self.profile = current
            self.profileChanged.emit(current)
