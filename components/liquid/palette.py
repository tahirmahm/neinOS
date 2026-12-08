#!/usr/bin/env python3
"""Native Qt Quick command palette."""
import argparse
import json
import os
from pathlib import Path
import sys
import uuid

from PySide6.QtCore import QObject, Property, QSettings, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

ASSETS = Path(__file__).resolve().parent
FRAME_LIMIT = 65536
OPERATIONS = {
    "apps": "app.launch",
    "files": "memory.search",
    "ask": "inference.ask",
    "agents": "workflow.submit",
    "status": "workflow.status",
    "cancel": "workflow.cancel",
    "replay": "workflow.replay",
}


def parameters(action, value):
    if action == "apps":
        return {"app": value}
    if action == "files":
        return {"query": value, "limit": 20}
    if action == "ask":
        return {"prompt": value}
    if action == "agents":
        queries = [line.strip() for line in value.splitlines() if line.strip()]
        if not 1 <= len(queries) <= 8 or any(len(query) > 400 for query in queries):
            raise ValueError("Enter one to eight search queries, each up to 400 characters.")
        return {"steps": [
            {"method": "memory.search", "params": {"query": query, "limit": 5}}
            for query in queries
        ]}
    if not value.isascii() or not value.isdecimal() or len(value) > 20:
        raise ValueError("Enter the numeric task ID.")
    job_id = int(value)
    if not 0 <= job_id < 2**64:
        raise ValueError("The task ID is outside the supported range.")
    return {"id": job_id}


def result_lines(action, result):
    if action == "files" and isinstance(result.get("hits"), list):
        return [
            {"title": hit["path"], "detail": str(hit.get("snippet", ""))}
            for hit in result["hits"] if isinstance(hit, dict) and isinstance(hit.get("path"), str)
        ]
    if action == "ask" and isinstance(result.get("text"), str):
        return [{"title": "", "detail": result["text"]}]
    if action == "apps":
        return [{"title": "Launch requested", "detail": ""}]
    if "id" in result and action in ("agents", "status", "replay", "cancel"):
        task_id = result["id"]
        state = result.get("state", "submitted")
        logs = result.get("logs", [])
        detail = "\n".join(
            f"Step {item.get('step', '?')} · {item.get('outcome', 'unknown')}"
            for item in logs if isinstance(item, dict)
        ) if isinstance(logs, list) else ""
        return [{"title": f"Task {task_id} · {state}", "detail": detail}]
    return [{"title": "", "detail": json.dumps(result, indent=2, ensure_ascii=False)}]


class Palette(QObject):
    changed = Signal()
    renderingChanged = Signal()

    def __init__(self):
        super().__init__()
        self.settings = QSettings()
        self._mode = self.settings.value("rendering", "Liquid")
        if self._mode not in ("Liquid", "Frost", "Solid"):
            self._mode = "Liquid"
        self._status = ""
        self._rows = []
        self._job = ""
        self.connection = None
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(lambda: self.finish("The system service timed out."))

    @Property(str, notify=renderingChanged)
    def rendering(self):
        return self._mode

    @Slot(str)
    def setRendering(self, mode):
        if mode in ("Liquid", "Frost", "Solid") and mode != self._mode:
            self._mode = mode
            self.settings.setValue("rendering", mode)
            self.renderingChanged.emit()

    @Property(bool, notify=changed)
    def busy(self):
        return self.connection is not None

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(str, notify=changed)
    def job(self):
        return self._job

    @Property("QVariantList", notify=changed)
    def rows(self):
        return self._rows

    @Slot()
    def clear(self):
        if not self.busy:
            self._status = ""
            self._rows = []
            self.changed.emit()

    @Slot(str, str)
    def submit(self, action, value):
        if self.busy or action not in OPERATIONS:
            return
        self.clear()
        value = value.strip()
        if not value:
            self.finish("Enter a value to continue.")
            return
        if len(value.encode("utf-8")) > 16_384:
            self.finish("The input exceeds 16 KiB.")
            return
        try:
            params = parameters(action, value)
        except ValueError as exc:
            self.finish(str(exc))
            return
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        if not runtime or not os.path.isabs(runtime):
            self.finish("The desktop session has no runtime directory.")
            return
        self._id = uuid.uuid4().hex
        request = {"v": 1, "id": self._id, "method": OPERATIONS[action], "params": params}
        frame = json.dumps(request, ensure_ascii=False).encode("utf-8") + b"\n"
        if len(frame) > FRAME_LIMIT:
            self.finish("The request exceeds the protocol frame limit.")
            return
        self.action = action
        self.connection = QLocalSocket(self)
        socket = self.connection
        socket.setReadBufferSize(FRAME_LIMIT + 1)
        socket.connected.connect(lambda: socket.write(frame))
        socket.readyRead.connect(self.receive)
        socket.errorOccurred.connect(self.socket_error)
        socket.disconnected.connect(self.disconnected)
        self.timeout.start(90_000 if action == "ask" else 8_000)
        self._status = "Waiting for the system service…"
        self.changed.emit()
        socket.connectToServer(str(Path(runtime) / "neinos/core.sock"))

    def socket_error(self, error):
        if self.connection is None or error == QLocalSocket.LocalSocketError.PeerClosedError:
            return
        self.finish("The system service is unavailable.")

    def disconnected(self):
        if self.connection is not None:
            self.receive()
        if self.connection is not None:
            self.finish("The system service closed the connection before replying.")

    def receive(self):
        socket = self.connection
        if socket is None:
            return
        if socket.bytesAvailable() > FRAME_LIMIT:
            self.finish("The reply exceeded the protocol frame limit.")
            return
        if not socket.canReadLine():
            return
        try:
            reply = json.loads(bytes(socket.readLine()))
            if not isinstance(reply, dict) or reply.get("v") != 1 or reply.get("id") != self._id:
                raise ValueError("Invalid response envelope")
            error = reply.get("error")
            result = reply.get("result")
            if socket.bytesAvailable():
                raise ValueError("Extra data after response frame")
            if isinstance(error, dict) and "result" not in reply:
                message = error.get("message")
                self.finish(message if isinstance(message, str) else "Request failed.")
                return
            if not isinstance(result, dict) or "error" in reply:
                raise ValueError("Invalid response data")
        except (ValueError, RecursionError):
            self.finish("The system service returned an invalid reply.")
            return
        if self.action in ("agents", "replay") and type(result.get("id")) is int:
            self._job = str(result["id"])
        self._rows = result_lines(self.action, result)
        if self.action == "files":
            self.finish("" if self._rows else "No indexed files match this query.")
        else:
            self.finish("")

    def finish(self, status):
        socket = self.connection
        self.connection = None
        self.timeout.stop()
        if socket is not None:
            socket.abort()
            socket.deleteLater()
        self._status = status
        self.changed.emit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, help="save a PNG of the rendered palette and exit")
    parser.add_argument("--rendering", choices=("Liquid", "Frost", "Solid"))
    args = parser.parse_args()
    app = QGuiApplication([sys.argv[0]])
    app.setOrganizationName("neinOS")
    app.setApplicationName("Palette")
    app.setDesktopFileName("org.neinos.Palette")
    app.setWindowIcon(QIcon(str(ASSETS / "assets/neinos.svg")))
    controller = Palette()
    if args.rendering:
        controller.setRendering(args.rendering)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("controller", controller)
    engine.load(QUrl.fromLocalFile(str(ASSETS / "Palette.qml")))
    if not engine.rootObjects():
        return 1
    if args.capture:
        def capture():
            window = engine.rootObjects()[0]
            if not isinstance(window, QQuickWindow):
                app.exit(1)
                return
            image = window.grabWindow()
            app.exit(0 if not image.isNull() and image.save(str(args.capture), "PNG") else 1)

        QTimer.singleShot(500, capture)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
