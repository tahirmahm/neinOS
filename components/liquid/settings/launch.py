#!/usr/bin/env python3
"""Launch native neinOS Settings, Control Centre or first-run setup."""

import argparse
import getpass
import math
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from services import (DisplayPreview, Preferences, ServiceError, SINK, application_links, command,
                      can_power_off, display_outputs, fallback_materials, materials, network,
                      notifications, product_version, sound)


def run_ui(mode, section):
    from PySide6.QtCore import QFileSystemWatcher, QObject, Property, QTimer, QUrl, Signal, Slot
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from shiboken6 import delete

    app = QGuiApplication([sys.argv[0]])
    app.setApplicationName("neinOS")
    app.setOrganizationName("neinOS")
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parents[1] / "design/icons/mark-dark.svg")))
    app.setDesktopFileName({"control": "org.neinos.ControlCentre", "setup": "org.neinos.Setup"}.get(
        mode, "org.neinos.Settings"))

    class Controller(QObject):
        prefsChanged = Signal()
        screensChanged = Signal()
        soundChanged = Signal()
        networkChanged = Signal()
        notificationsChanged = Signal()
        powerChanged = Signal()
        materialsChanged = Signal()
        previewChanged = Signal()
        scalePreviewFinished = Signal(bool)
        noticeChanged = Signal()
        jobDone = Signal(str, object, object)

        def __init__(self):
            super().__init__()
            self.store = Preferences()
            self.preview_service = DisplayPreview(self.store)
            self.pool = ThreadPoolExecutor(max_workers=4)
            self.jobs = {}
            self.stopping = False
            self._prefs = {}
            self._screens = []
            self._sound = {}
            self._network = {}
            self._notifications = {}
            self._power = False
            self._materials = fallback_materials()
            self._preview = {}
            self._notice = {}
            self.jobDone.connect(self._receive)
            self._load_preferences()
            self.watcher = QFileSystemWatcher(self)
            try:
                self.store.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
                self.watcher.addPath(str(self.store.directory))
                self.watcher.directoryChanged.connect(self._reload)
            except OSError:
                self._announce("Settings cannot be watched in this session.", "error")
            self.status_timer = QTimer(self)
            self.status_timer.setInterval(4500)
            self.status_timer.timeout.connect(self.refreshStatus)
            self.status_timer.start()
            self.preview_timer = QTimer(self)
            self.preview_timer.setInterval(250)
            self.preview_timer.timeout.connect(self._tick)
            self.notice_timer = QTimer(self)
            self.notice_timer.setSingleShot(True)
            self.notice_timer.timeout.connect(self._clear_notice)
            QTimer.singleShot(0, self.refresh)

        def _submit(self, key, work, finished):
            if key in self.jobs or self.stopping:
                return False
            self.jobs[key] = finished
            future = self.pool.submit(work)

            def notify(result):
                try:
                    value, error = result.result(), None
                except (OSError, ValueError, ServiceError) as failure:
                    value, error = None, str(failure)
                except Exception:
                    value, error = None, "The local service failed to respond."
                if not self.stopping:
                    self.jobDone.emit(key, value, error)

            future.add_done_callback(notify)
            return True

        @Slot(str, object, object)
        def _receive(self, key, result, error):
            if finished := self.jobs.pop(key, None):
                finished(result, error)

        def _announce(self, message, kind="success"):
            self._notice = {"text": message, "kind": kind}
            self.noticeChanged.emit()
            if hasattr(self, "notice_timer"):
                self.notice_timer.start(6200 if kind == "error" else 3600)

        def _clear_notice(self):
            self._notice = {}
            self.noticeChanged.emit()

        def _load_preferences(self):
            try:
                updated = self.store.read()
            except (OSError, ValueError):
                self._announce("The existing preferences file could not be read.", "error")
                return
            if updated != self._prefs:
                self._prefs = updated
                self.prefsChanged.emit()

        @Slot(str)
        def _reload(self, _):
            previous = self._prefs.get("appearance")
            self._load_preferences()
            if previous != self._prefs.get("appearance"):
                self._refresh_materials()

        def _supply(self, key, work, field, event):
            def ready(result, error):
                if not error:
                    setattr(self, field, result)
                    event.emit()

            self._submit(key, work, ready)

        def _refresh_materials(self):
            self._supply("materials", materials, "_materials", self.materialsChanged)

        def _refresh_displays(self):
            self._supply("displays", display_outputs, "_screens", self.screensChanged)

        @Slot()
        def refreshStatus(self):
            if "sound-write" not in self.jobs:
                self._supply("sound", sound, "_sound", self.soundChanged)
            if "network-write" not in self.jobs:
                self._supply("network", network, "_network", self.networkChanged)
            if mode == "control" and "notifications-write" not in self.jobs:
                self._supply("notifications", notifications, "_notifications", self.notificationsChanged)

        @Slot()
        def refresh(self):
            self.refreshStatus()
            self._refresh_displays()
            self._refresh_materials()
            if mode == "control":
                self._supply("power", can_power_off, "_power", self.powerChanged)

        @Property("QVariantMap", notify=prefsChanged)
        def prefs(self):
            return self._prefs

        @Property("QVariantList", notify=screensChanged)
        def screens(self):
            return self._screens

        @Property("QVariantMap", notify=soundChanged)
        def audio(self):
            return self._sound

        @Property("QVariantMap", notify=networkChanged)
        def connectivity(self):
            return self._network

        @Property("QVariantMap", notify=notificationsChanged)
        def notifications(self):
            return self._notifications

        @Property(bool, notify=powerChanged)
        def powerAvailable(self):
            return self._power

        @Property("QVariantMap", notify=materialsChanged)
        def materials(self):
            return self._materials

        @Property("QVariantMap", notify=previewChanged)
        def preview(self):
            return self._preview

        @Property("QVariantMap", notify=noticeChanged)
        def notice(self):
            return self._notice

        @Property("QVariantMap", constant=True)
        def links(self):
            return application_links()

        @Property(str, constant=True)
        def initialMode(self):
            return mode

        @Property(str, constant=True)
        def initialSection(self):
            return section

        @Property(str, constant=True)
        def account(self):
            return getpass.getuser()

        @Property(str, constant=True)
        def version(self):
            return product_version()

        def _persist(self, mutate, message=""):
            try:
                self._prefs = self.store.update(mutate)
                self.prefsChanged.emit()
                if message:
                    self._announce(message)
                return True
            except (OSError, ServiceError) as error:
                self._announce(str(error), "error")
                return False

        @Slot(str)
        def selectScheme(self, name):
            if name in ("light", "dark", "system"):
                self._persist(lambda data: data.update(scheme=name))

        @Slot(str)
        def selectMaterial(self, name):
            profile = self._materials["profiles"].get(name, {})
            if profile.get("available") and self._persist(lambda data: data.update(appearance=name)):
                self._refresh_materials()

        @Slot(bool)
        def setReducedMotion(self, value):
            self._persist(lambda data: data.update(reducedMotion=value))

        @Slot()
        def resetAppearance(self):
            if self._persist(lambda data: data.update(appearance="Auto", scheme="system", reducedMotion=False),
                             "Default appearance restored."):
                self._refresh_materials()

        @Slot(result=bool)
        def completeSetup(self):
            return self._persist(lambda data: data.update(setupComplete=True))

        @Slot(str, float)
        def previewScale(self, output, target):
            if self._preview:
                return

            def started(state, error):
                if error:
                    self._announce(error, "error")
                elif state:
                    self._preview = dict(state, remaining=max(0, math.ceil(state["expires"] - time.monotonic())))
                    self.previewChanged.emit()
                    self.preview_timer.start()
                if not state:
                    self.scalePreviewFinished.emit(False)
                self._refresh_displays()

            watchdog = [sys.executable, str(Path(__file__).resolve()), "--display-watchdog"]
            self._submit("preview", lambda: self.preview_service.start(output, target, watchdog), started)

        def _tick(self):
            remaining = max(0, math.ceil(self._preview.get("expires", 0) - time.monotonic()))
            if remaining != self._preview.get("remaining"):
                self._preview["remaining"] = remaining
                self.previewChanged.emit()
            if not remaining:
                self.finishScale(False)

        @Slot(bool)
        def finishScale(self, keep):
            token = self._preview.get("token")
            if not token:
                return

            def finished(kept, error):
                self._preview = {}
                self.preview_timer.stop()
                self.previewChanged.emit()
                self.scalePreviewFinished.emit(bool(kept))
                if error:
                    self._announce(error, "error")
                else:
                    self._announce("Display scale saved." if kept else "Display scale restored.")
                self._load_preferences()
                self._refresh_displays()

            self._submit("preview", lambda: self.preview_service.finish(token, keep), finished)

        def _system_change(self, key, args):
            def finished(_, error):
                if error:
                    self._announce(error, "error")
                self.refreshStatus()

            self._submit(key, lambda: command(*args), finished)

        @Slot(int)
        def setVolume(self, value):
            if self._sound.get("available") and 0 <= value <= 100:
                self._system_change("sound-write", ["wpctl", "set-volume", SINK, f"{value}%", "--limit", "1.0"])

        @Slot()
        def toggleMute(self):
            if self._sound.get("available"):
                self._system_change("sound-write", ["wpctl", "set-mute", SINK, "toggle"])

        @Slot(str)
        def selectOutput(self, sink_id):
            if sink_id.isdecimal() and any(row["id"] == sink_id for row in self._sound.get("outputs", [])):
                self._system_change("sound-write", ["wpctl", "set-default", sink_id])

        @Slot(bool)
        def setWifi(self, value):
            if self._network.get("wifiAvailable"):
                self._system_change("network-write", ["nmcli", "radio", "wifi", "on" if value else "off"])

        @Slot(bool)
        def setQuiet(self, value):
            if self._notifications.get("available"):
                self._system_change("notifications-write", ["makoctl", "mode", "-a" if value else "-r", "do-not-disturb"])

        @Slot()
        def shutDown(self):
            if self._power:
                self._system_change("power-write", ["systemctl", "poweroff", "--no-wall"])

        @Slot(str)
        def openTarget(self, name):
            commands = {
                "network": ["nm-connection-editor"],
                "models": ["neinos-intelligence", "models"],
                "plugins": ["neinos-plugins"],
                "settings": ["neinos-system"],
                "display": ["neinos-system", "settings", "display"],
                "appearance": ["neinos-system", "settings", "appearance"],
            }
            if name not in commands:
                return
            try:
                subprocess.Popen(commands[name], stdin=subprocess.DEVNULL, start_new_session=True)
            except OSError:
                self._announce("This settings tool is unavailable.", "error")

        def stop(self):
            self.stopping = True
            self.pool.shutdown(wait=False, cancel_futures=True)

    controller = Controller()
    app.aboutToQuit.connect(controller.stop)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("settings", controller)
    engine.load(QUrl.fromLocalFile(str(Path(__file__).with_name("System.qml"))))
    if not engine.rootObjects():
        controller.stop()
        return 1
    status = app.exec()
    # Dispose the native windows while the controller is still available to QML.
    delete(engine)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=("settings", "control", "setup"), default="settings")
    parser.add_argument("section", nargs="?", default="appearance")
    parser.add_argument("--display-watchdog", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.display_watchdog:
        DisplayPreview(Preferences()).watchdog(args.display_watchdog)
        return 0
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    return run_ui(args.mode, args.section)


if __name__ == "__main__":
    sys.exit(main())
