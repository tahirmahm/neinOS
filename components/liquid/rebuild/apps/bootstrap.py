#!/usr/bin/env python3
"""Attach the visual preview compositor adapter to the original QML engine."""

import importlib.util
import os
from pathlib import Path
import runpy
import sys

from PySide6 import QtQml
from PySide6.QtCore import QObject, Property, Signal
from PySide6.QtQuick import QQuickWindow


class PreviewMaterial(QObject):
    profileChanged = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self._profile = "solid"

    @Property(str, notify=profileChanged)
    def profile(self):
        return self._profile

    def set_profile(self, profile):
        if profile != self._profile:
            self._profile = profile
            self.profileChanged.emit()


class PreviewEngine(QtQml.QQmlApplicationEngine):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.material = PreviewMaterial(self)
        self.backdrops = []
        self.rootContext().setContextProperty("visualPreview", self.material)
        self.objectCreated.connect(self.attach_backdrop)

    def attach_backdrop(self, window, _):
        if not isinstance(window, QQuickWindow) or not os.environ.get("NEINOS_VISUAL_EFFECT_LIBRARY"):
            return
        if importlib.util.find_spec("visual_effects") is None:
            return

        from visual_effects import WindowBackdrop

        role = window.property("neinosSurfaceRole") or "panel"
        radius = int(window.property("neinosRadius") or 0)
        backdrop = WindowBackdrop(window, role, radius)
        backdrop.profileChanged.connect(self.material.set_profile)
        self.backdrops.append(backdrop)

        def update_radius():
            backdrop.radius = int(window.property("neinosRadius") or 0)

        window.widthChanged.connect(update_radius)
        window.heightChanged.connect(update_radius)
        window.visibilityChanged.connect(update_radius)


def main():
    launcher = Path(sys.argv[1])
    sys.argv = sys.argv[1:]
    sys.path.insert(0, str(launcher.parent))
    QQuickWindow.setDefaultAlphaBuffer(True)
    QtQml.QQmlApplicationEngine = PreviewEngine
    runpy.run_path(str(launcher), run_name="__main__")


if __name__ == "__main__":
    main()
