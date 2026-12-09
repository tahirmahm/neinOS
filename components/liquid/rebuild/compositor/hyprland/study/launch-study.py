#!/usr/bin/env python3

from pathlib import Path
import sys

from PySide6.QtCore import QObject, QProcess, QUrl, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine


class DesktopAdapter(QObject):
    @Slot(str)
    def activate(self, app):
        if app in ("files", "terminal"):
            QProcess.startDetached("neinos-shell", ["activate", app])


def main():
    app = QGuiApplication(sys.argv)
    app.setDesktopFileName("org.neinos.DockStudy")
    adapter = DesktopAdapter(app)
    engine = QQmlApplicationEngine(app)
    engine.rootContext().setContextProperty("desktopAdapter", adapter)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("HostStudy.qml").resolve())))
    if not engine.rootObjects():
        return 1
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
