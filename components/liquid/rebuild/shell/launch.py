#!/usr/bin/env python3
"""Run the native neinOS shell surfaces on an isolated or installed Wayland session."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

from PySide6.QtCore import QObject, QPointF, Property, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QPainterPath, QRegion, QWindow
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow
from shiboken6 import delete, getCppPointer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "settings"))
from services import Preferences, SINK, ServiceError, command, network, notifications, sound

sys.path.insert(0, str(HERE.parent / "bridge"))
try:
    from visual_effects import WindowBackdrop, effective_profile
except ModuleNotFoundError as error:
    if error.name != "visual_effects":
        raise
    WindowBackdrop = None

    def effective_profile():
        return "solid"


APPLICATIONS = {
    "launcher": (("neinos-shell", "launcher"), ("fuzzel",)),
    "workspaces": (("neinos-shell", "workspaces"),),
    "agents": (("neinos-intelligence", "agents"),),
    "files": (("thunar",),),
    "browser": (("firefox-esr",), ("firefox",)),
    "terminal": (("foot",),),
    "intelligence": (("neinos-intelligence", "command"),),
    "settings": (("neinos-system",),),
    "network": (("neinos-system", "settings", "network"),),
    "displays": (("neinos-system", "settings", "display"),),
    "audio": (("neinos-system", "settings", "sound"),),
    "trash": (("thunar", "trash:///"),),
}
APP_VIEWS = {
    "agents": ("intelligence", "agents"),
    "intelligence": ("intelligence", "command"),
    "settings": ("settings", "appearance"),
    "network": ("settings", "network"),
    "displays": ("settings", "display"),
    "audio": ("settings", "sound"),
}
APP_IDS = {
    "files": ("thunar", "org.xfce.Thunar"),
    "browser": ("firefox-esr", "firefox", "org.mozilla.firefox"),
    "terminal": ("foot", "org.codeberg.dnkl.foot"),
    "intelligence": ("org.neinos.Intelligence", "org.neinos.Palette"),
    "settings": ("org.neinos.Settings",),
}

# Role, silhouette radius, anchors, layer, keyboard, exclusive area, margins.
SURFACES = {
    "bar": ("menu", 0, 13, 2, 2, 31, 0, 0, 0, 0),
    "dock": ("dock", 26, 2, 2, 2, 0, 0, 0, 0, 16),
    "dismissal": ("dismissal", 0, 15, 2, 0, -1, 0, 0, 0, 0),
    "control": ("control", 26, 9, 3, 2, -1, 0, 39, 15, 0),
}


def qt_layers(path):
    layer = ctypes.CDLL(path)
    layer.neinos_shell_enable_layers.argtypes = ()
    layer.neinos_shell_enable_layers.restype = None
    layer.neinos_shell_configure_layer.argtypes = (
        ctypes.c_void_p, ctypes.c_char_p, *([ctypes.c_int] * 9),
    )
    layer.neinos_shell_configure_layer.restype = None
    layer.neinos_shell_enable_layers()
    return layer


def mask_corners(window, radius):
    width, height = window.width(), window.height()
    radius = min(radius, width / 2, height / 2)
    if radius <= 0:
        return
    # The same exponent is used on the matching visual silhouette.
    path = QPainterPath()
    for quarter, (x, y) in enumerate(((width - radius, radius), (width - radius, height - radius),
                                     (radius, height - radius), (radius, radius))):
        for step in range(13):
            angle = (quarter - 1 + step / 12) * math.pi / 2
            cos, sin = math.cos(angle), math.sin(angle)
            point = QPointF(x + radius * math.copysign(abs(cos) ** 0.5, cos),
                            y + radius * math.copysign(abs(sin) ** 0.5, sin))
            if quarter == step == 0:
                path.moveTo(point)
            else:
                path.lineTo(point)
    path.closeSubpath()
    window.setMask(QRegion(path.toFillPolygon().toPolygon()))


def connection_state():
    result = network()
    if result.get("available"):
        return result
    try:
        routes = Path("/proc/net/route").read_text(encoding="utf-8").splitlines()[1:]
        for route in routes:
            device, destination, _gateway, flags, *_ = route.split()
            if destination == "00000000" and int(flags, 16) & 1:
                result["stateLabel"] = "Network configured"
                break
    except (OSError, ValueError):
        pass
    return result


class Shell(QObject):
    stateChanged = Signal()
    noticeChanged = Signal()
    profileChanged = Signal()
    jobDone = Signal(str, object, str)

    def __init__(self, profile, apps_root):
        super().__init__()
        self._profile = profile
        self.apps_preview = apps_root / "preview.py"
        self._state = {}
        self._notice = ""
        self.preferences = Preferences()
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="neinos-shell")
        self.pending = set()
        self.connecting_volume = None
        self.jobDone.connect(self.complete)
        self.timer = QTimer(self, interval=3500)
        self.timer.timeout.connect(self.refresh)
        self.volume_timer = QTimer(self, interval=70, singleShot=True)
        self.volume_timer.timeout.connect(self.flush_volume)
        self.refresh()
        self.timer.start()

    @Property(str, notify=profileChanged)
    def profile(self):
        return self._profile

    @Slot(str)
    def setProfile(self, profile):
        if self._profile != profile:
            self._profile = profile
            self.profileChanged.emit()

    @Property(str, notify=stateChanged)
    def scheme(self):
        return self._state.get("scheme", "system")

    @Property(bool, notify=stateChanged)
    def reducedMotion(self):
        return self._state.get("reducedMotion", False)

    @Property("QVariantMap", notify=stateChanged)
    def audio(self):
        return self._state.get("audio", {})

    @Property("QVariantMap", notify=stateChanged)
    def connections(self):
        return self._state.get("connections", {})

    @Property("QVariantMap", notify=stateChanged)
    def quiet(self):
        return self._state.get("quiet", {})

    @Property("QStringList", notify=stateChanged)
    def running(self):
        return self._state.get("running", [])

    @Property("QStringList", notify=stateChanged)
    def available(self):
        return self._state.get("available", [])

    @Property(str, notify=noticeChanged)
    def notice(self):
        return self._notice

    def report(self, message):
        if self._notice != message:
            self._notice = message
            self.noticeChanged.emit()

    def app_command(self, name):
        if name in APP_VIEWS and self.apps_preview.is_file():
            return (sys.executable, str(self.apps_preview), *APP_VIEWS[name])
        return next((args for args in APPLICATIONS.get(name, ()) if shutil.which(args[0])), ())

    def state(self):
        try:
            listed = command("wlrctl", "toplevel", "list")
            ids = {line.partition(": ")[0].lower() for line in listed.splitlines()}
        except ServiceError:
            ids = set()
        try:
            preferences = self.preferences.read()
        except (OSError, ValueError):
            preferences = {}
        return {
            "scheme": preferences.get("scheme", "system"),
            "reducedMotion": bool(preferences.get("reducedMotion", False)),
            "audio": sound(), "connections": connection_state(), "quiet": notifications(),
            "running": [app for app, matches in APP_IDS.items() if ids.intersection(item.lower() for item in matches)],
            "available": [app for app in APPLICATIONS if self.app_command(app)],
        }

    def enqueue(self, key, work):
        if key in self.pending:
            return
        self.pending.add(key)

        def finish(future):
            try:
                self.jobDone.emit(key, future.result(), "")
            except (OSError, ServiceError, ValueError) as error:
                self.jobDone.emit(key, None, str(error))

        self.pool.submit(work).add_done_callback(finish)

    @Slot(str, object, str)
    def complete(self, key, value, error):
        self.pending.discard(key)
        if error:
            self.report(error)
        elif key == "refresh":
            if value != self._state:
                self._state = value
                self.stateChanged.emit()
        else:
            self.report("")
        if key == "volume" and self.connecting_volume is not None:
            self.flush_volume()
        if key != "refresh":
            self.refresh()

    @Slot()
    def refresh(self):
        self.enqueue("refresh", self.state)

    @Slot(str)
    def openApp(self, name):
        args = self.app_command(name)
        if not args:
            self.report("This application is unavailable in this session.")
            return

        def activate():
            if name in self.running:
                for app_id in APP_IDS.get(name, ()):
                    try:
                        command("wlrctl", "toplevel", "focus", f"app_id:{app_id}")
                        return
                    except ServiceError:
                        continue
            # Child applications use their normal shell or toplevel protocol.
            environment = dict(os.environ)
            environment.pop("QT_WAYLAND_SHELL_INTEGRATION", None)
            subprocess.Popen(args, env=environment, stdin=subprocess.DEVNULL, start_new_session=True)

        self.enqueue(f"open-{name}", activate)

    @Slot(int)
    def setVolume(self, value):
        if self.audio.get("available"):
            self.connecting_volume = max(0, min(100, value))
            self.volume_timer.start()

    @Slot()
    def flush_volume(self):
        if self.connecting_volume is None or "volume" in self.pending:
            return
        value, self.connecting_volume = self.connecting_volume, None
        self.enqueue("volume", lambda: command("wpctl", "set-volume", SINK, f"{value}%"))

    @Slot()
    def toggleMuted(self):
        if self.audio.get("available"):
            self.enqueue("mute", lambda: command("wpctl", "set-mute", SINK, "toggle"))

    @Slot(str)
    def chooseOutput(self, output):
        if output.isdigit() and any(item["id"] == output for item in self.audio.get("outputs", [])):
            self.enqueue("output", lambda: command("wpctl", "set-default", output))

    @Slot()
    def toggleWifi(self):
        if self.connections.get("wifiAvailable"):
            target = "off" if self.connections.get("wifiEnabled") else "on"
            self.enqueue("wifi", lambda: command("nmcli", "radio", "wifi", target))

    @Slot(bool)
    def setDark(self, enabled):
        scheme = "dark" if enabled else "light"
        self.enqueue("appearance", lambda: self.preferences.update(lambda prefs: prefs.update(scheme=scheme)))

    @Slot()
    def toggleQuiet(self):
        if self.quiet.get("available"):
            option = "-r" if self.quiet.get("quiet") else "-a"
            self.enqueue("quiet", lambda: command("makoctl", "mode", option, "do-not-disturb"))


def place_x11(app, windows):
    def update(*_arguments):
        screen = app.primaryScreen().geometry()
        windows["bar"].setGeometry(screen.x(), screen.y(), screen.width(), 31)
        dock = windows["dock"]
        dock.setPosition(screen.x() + (screen.width() - dock.width()) // 2, screen.bottom() - dock.height() - 15)
        windows["dismissal"].setGeometry(screen)
        control = windows["control"]
        control.setPosition(screen.right() - control.width() - 14, screen.y() + 39)

    app.primaryScreen().geometryChanged.connect(update)
    app.primaryScreenChanged.connect(update)
    windows["dock"].widthChanged.connect(update)
    windows["dock"].heightChanged.connect(update)
    windows["control"].widthChanged.connect(update)
    windows["dismissal"].visibleChanged.connect(update)
    update()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layer-bridge", default=str(HERE / "libneinos-shell-layers.so"))
    parser.add_argument("--apps-root", type=lambda value: Path(value).resolve(), default=HERE.parent / "apps")
    parser.add_argument("--platform", choices=("wayland", "x11"),
                        default="x11" if os.environ.get("QT_QPA_PLATFORM") == "xcb" else "wayland")
    options = parser.parse_args()
    layer = None
    if options.platform == "wayland":
        try:
            layer = qt_layers(options.layer_bridge)
        except (OSError, AttributeError) as error:
            parser.exit(1, f"Native layer bridge unavailable: {error}\n")
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    platform = "wayland" if layer else "xcb"
    os.environ["QT_QPA_PLATFORM"] = platform
    QQuickWindow.setDefaultAlphaBuffer(True)
    app = QGuiApplication([sys.argv[0]])
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("neinOS Shell")
    if app.platformName() != platform:
        parser.exit(1, f"A native {options.platform} session is required.\n")
    bridge = Shell(effective_profile(), options.apps_root)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("shellService", bridge)
    engine.load(QUrl.fromLocalFile(str(HERE / "Shell.qml")))
    if not engine.rootObjects():
        return 1
    root = engine.rootObjects()[0]
    windows = {}
    effects = []
    for property_name, (role, radius, *arguments) in SURFACES.items():
        window = root.findChild(QWindow, f"neinos-{property_name}")
        if window is None:
            parser.exit(1, f"Native shell surface missing: {property_name}\n")
        windows[property_name] = window
        if layer:
            layer.neinos_shell_configure_layer(getCppPointer(window)[0], role.encode(), radius, *arguments)
        else:
            window.setProperty("neinosSurfaceRole", role)
            window.setProperty("neinosRadius", radius)
        if WindowBackdrop and role != "dismissal":
            effect = WindowBackdrop(window, role, radius)
            effect.profileChanged.connect(bridge.setProfile)
            effects.append(effect)
        if radius:
            callback = lambda *_signal, window=window, radius=radius: mask_corners(window, radius)
            window.widthChanged.connect(callback)
            window.heightChanged.connect(callback)
            callback()
    if not layer:
        place_x11(app, windows)
    windows["bar"].show()
    windows["dock"].show()
    status = app.exec()
    bridge.pool.shutdown(cancel_futures=True)
    delete(engine)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
