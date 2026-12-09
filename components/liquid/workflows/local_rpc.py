"""Bounded, asynchronous IPC for the trusted Workflows desktop client."""

import json
import os
import stat
import uuid
from pathlib import Path

from PySide6.QtCore import QObject, QTimer
from PySide6.QtNetwork import QLocalSocket


FRAME_LIMIT = 65536


class LocalRpc(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.socket = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.timed_out)

    def invoke(self, method, params, result, failed, timeout=8000):
        if self.socket is not None:
            return False
        runtime = Path(os.environ.get("XDG_RUNTIME_DIR", ""))
        path = runtime / "neinos/core.sock"
        try:
            if not runtime.is_absolute():
                raise OSError
            details = path.lstat()
            directory = path.parent.lstat()
            if not stat.S_ISSOCK(details.st_mode) or details.st_uid != os.getuid() or details.st_mode & 0o077:
                raise OSError
            if not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid() or directory.st_mode & 0o077:
                raise OSError
        except OSError:
            QTimer.singleShot(0, lambda: failed("service_unavailable"))
            return True
        tag = uuid.uuid4().hex
        frame = json.dumps({"v": 1, "id": tag, "method": method, "params": params}).encode() + b"\n"
        if len(frame) > FRAME_LIMIT:
            QTimer.singleShot(0, lambda: failed("invalid_params"))
            return True
        connection = QLocalSocket(self)
        self.socket = connection
        self.tag = tag
        self.result = result
        self.failed = failed
        connection.setReadBufferSize(FRAME_LIMIT + 1)
        connection.connected.connect(lambda: connection.write(frame))
        connection.readyRead.connect(lambda: self.receive(connection))
        connection.disconnected.connect(lambda: self.disconnected(connection))
        connection.errorOccurred.connect(lambda error: self.socket_error(connection, error))
        self.timer.start(timeout)
        connection.connectToServer(str(path))
        return True

    def socket_error(self, connection, error):
        if connection is self.socket and error != QLocalSocket.LocalSocketError.PeerClosedError:
            self.finish("service_unavailable")

    def disconnected(self, connection):
        if connection is self.socket:
            self.receive(connection)
        if connection is self.socket:
            self.finish("incomplete_reply")

    def timed_out(self):
        if self.socket is not None:
            self.finish("request_timeout")

    def receive(self, connection):
        if connection is not self.socket:
            return
        if connection.bytesAvailable() > FRAME_LIMIT:
            self.finish("invalid_reply")
            return
        if not connection.canReadLine():
            return
        try:
            frame = json.loads(bytes(connection.readLine()))
            if not isinstance(frame, dict) or type(frame.get("v")) is not int or frame["v"] != 1:
                raise ValueError
            if frame.get("id") != self.tag or connection.bytesAvailable():
                raise ValueError
            if isinstance(frame.get("result"), dict) and "error" not in frame:
                self.finish(None, frame["result"])
                return
            if isinstance(frame.get("error"), dict) and "result" not in frame:
                code = frame["error"].get("code")
                if isinstance(code, str):
                    self.finish(code)
                    return
        except (ValueError, RecursionError):
            pass
        self.finish("invalid_reply")

    def discard(self):
        connection = self.socket
        self.socket = None
        self.timer.stop()
        if connection is not None:
            connection.abort()
            connection.deleteLater()

    def finish(self, error, payload=None):
        on_result, on_error = self.result, self.failed
        self.discard()
        if error is None:
            on_result(payload)
        else:
            on_error(error)
