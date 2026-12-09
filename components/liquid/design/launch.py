#!/usr/bin/env python3
"""Run the native nein Liquid component gallery."""

import json
import os
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

HERE = Path(__file__).resolve().parent


def appearance():
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        prefs = json.loads((config / "neinos-shell" / "settings.json").read_text())
    except (OSError, ValueError):
        prefs = {}
    if not isinstance(prefs, dict):
        prefs = {}
    scheme = prefs.get("scheme", "system")
    if scheme not in ("light", "dark", "system"):
        scheme = "system"
    return {"initialScheme": scheme, "initialReducedMotion": prefs.get("reducedMotion") is True}


def create_gallery(app):
    app.setApplicationName("nein Liquid")
    app.setDesktopFileName("org.neinos.Gallery")
    app.setWindowIcon(QIcon(str(HERE / "icons" / "mark-dark.svg")))
    engine = QQmlApplicationEngine()
    engine.setInitialProperties(appearance())
    engine.load(QUrl.fromLocalFile(str(HERE / "Gallery.qml")))
    roots = engine.rootObjects()
    if not roots or not isinstance(roots[0], QQuickWindow):
        raise RuntimeError("The Qt Quick gallery could not start.")
    return engine, roots[0]


def main():
    app = QGuiApplication(sys.argv)
    engine, window = create_gallery(app)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
