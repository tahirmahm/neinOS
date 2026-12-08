"""Development fixture for the real Qt socket client and QML renderer."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtNetwork import QLocalServer
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickWindow

from palette import ASSETS, FRAME_LIMIT, Palette, parameters

APP = QGuiApplication([])
APP.setOrganizationName("neinOS tests")
APP.setApplicationName("Palette")


class PaletteTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        runtime = Path(self.temp.name)
        os.environ["XDG_RUNTIME_DIR"] = self.temp.name
        os.environ["XDG_CONFIG_HOME"] = self.temp.name
        parent = runtime / "neinos"
        parent.mkdir(mode=0o700)
        self.server = QLocalServer()
        self.addCleanup(self.server.close)
        self.assertTrue(self.server.listen(str(parent / "core.sock")))
        self.server.newConnection.connect(self.accept)
        self.requests = []
        self.handler = lambda request: {"text": "Test reply"}

    def accept(self):
        incoming = self.server.nextPendingConnection()
        incoming.readyRead.connect(lambda: self.reply(incoming))
        self.reply(incoming)

    def reply(self, incoming):
        if not incoming.canReadLine():
            return
        request = json.loads(bytes(incoming.readLine()))
        self.requests.append(request)
        result = self.handler(request)
        if isinstance(result, bytes):
            frame = result
        else:
            response = {"v": 1, "id": request["id"], "result": result}
            frame = json.dumps(response).encode() + b"\n"
        incoming.write(frame)
        incoming.disconnectFromServer()

    def drive(self, controller, action, value):
        wait = QEventLoop()
        complete = lambda: wait.quit() if not controller.busy else None
        controller.changed.connect(complete)
        controller.submit(action, value)
        if controller.busy:
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(wait.quit)
            timer.start(2000)
            wait.exec()
        controller.changed.disconnect(complete)
        self.assertFalse(controller.busy, "Request did not complete in two seconds")

    def test_round_trip_all_palette_actions(self):
        controller = Palette()
        cases = [
            ("apps", "files", "app.launch", {"app": "files"}, {}, "Launch requested"),
            ("files", "budget", "memory.search", {"query": "budget", "limit": 20},
             {"hits": [{"path": "/test/budget.txt", "snippet": "<b>literal</b>"}]}, "/test/budget.txt"),
            ("ask", "Hello", "inference.ask", {"prompt": "Hello"}, {"text": "Test reply"}, ""),
            ("agents", "budget\nforecast", "workflow.submit", {"steps": [
                {"method": "memory.search", "params": {"query": "budget", "limit": 5}},
                {"method": "memory.search", "params": {"query": "forecast", "limit": 5}},
            ]}, {"id": 13}, "Task 13 · submitted"),
            ("status", "13", "workflow.status", {"id": 13}, {"id": 13, "state": "running"}, "Task 13 · running"),
            ("cancel", "13", "workflow.cancel", {"id": 13}, {"id": 13, "state": "cancelled"}, "Task 13 · cancelled"),
            ("replay", "13", "workflow.replay", {"id": 13}, {"id": 14}, "Task 14 · submitted"),
        ]
        for action, value, method, params, response, title in cases:
            with self.subTest(action=action):
                self.handler = lambda request, response=response: response
                self.drive(controller, action, value)
                request = self.requests[-1]
                self.assertEqual(request["v"], 1)
                self.assertTrue(request["id"])
                self.assertEqual(request["method"], method)
                self.assertEqual(request["params"], params)
                self.assertEqual(controller.rows[0]["title"], title)
                self.assertFalse(controller.status)
        self.assertEqual(controller.job, "14")

    def test_report_approval_is_bound_to_a_reviewed_run(self):
        controller = Palette()
        controller.approveReport()
        self.assertFalse(self.requests)
        controller.startReport("Summarize", "../escape.md")
        self.assertIn("project-relative", controller.status)
        self.assertFalse(self.requests)

        proposal = "a" * 64
        draft = {
            "id": 13, "state": "awaiting_approval", "draft": {
                "path": "report.md", "text": "The reviewed report.", "proposal": proposal,
            },
        }
        self.handler = lambda _request: draft
        self.drive(controller, "report-status", "12")
        self.assertFalse(controller.draftPath)
        self.drive(controller, "report-status", "13")
        self.assertEqual(controller.draftPath, "report.md")
        self.assertEqual(controller.rows[-1]["detail"], "The reviewed report.")
        controller.clear()
        controller.approveReport()
        self.assertEqual(len(self.requests), 2)
        self.drive(controller, "report-status", "13")
        self.handler = lambda _request: {"id": 13, "state": "succeeded", "receipt": {"path": "report.md"}}
        controller.approveReport()
        wait = QEventLoop()
        complete = lambda: wait.quit() if not controller.busy else None
        controller.changed.connect(complete)
        if controller.busy:
            QTimer.singleShot(2000, wait.quit)
            wait.exec()
        controller.changed.disconnect(complete)
        self.assertFalse(controller.busy)
        self.assertEqual(self.requests[-1]["method"], "agents.approve")
        self.assertEqual(self.requests[-1]["params"], {"id": 13, "proposal": proposal})
        self.assertEqual(controller.rows[0]["title"], "Report 13 · succeeded")

    def test_invalid_queries_and_ids(self):
        for action, value in [("agents", "\n"), ("agents", "x" * 401),
                              ("status", "-1"), ("cancel", str(2**64))]:
            with self.subTest(action=action, value=value[:30]), self.assertRaises(ValueError):
                parameters(action, value)
        controller = Palette()
        self.drive(controller, "ask", "🙂" * 4100)
        self.assertIn("16 KiB", controller.status)
        self.assertFalse(self.requests)

    def test_response_validation_and_retry(self):
        controller = Palette()
        for frame, error in [
            (b'{"v":1,"id":"bad","result":{}}\n', "invalid reply"),
            (b"x" * (FRAME_LIMIT + 1), "frame limit"),
            (b'{"v":1', "before replying"),
        ]:
            with self.subTest(error=error):
                self.handler = lambda request, frame=frame: frame
                self.drive(controller, "ask", "Hello")
                self.assertIn(error, controller.status)
                self.assertFalse(controller.rows)
        self.handler = lambda request: {
            "text": "Recovered"
        }
        self.drive(controller, "ask", "Hello")
        self.assertEqual(controller.rows[0]["detail"], "Recovered")

    def test_qml_renders_three_modes(self):
        controller = Palette()
        engine = QQmlApplicationEngine()
        engine.rootContext().setContextProperty("controller", controller)
        engine.load(QUrl.fromLocalFile(str(ASSETS / "Palette.qml")))
        self.assertEqual(len(engine.rootObjects()), 1)
        window = engine.rootObjects()[0]
        self.assertIsInstance(window, QQuickWindow)
        colors = set()
        for mode in ("Liquid", "Frost", "Solid"):
            controller.setRendering(mode)
            loop = QEventLoop()
            QTimer.singleShot(100, loop.quit)
            loop.exec()
            image = window.grabWindow()
            self.assertFalse(image.isNull())
            colors.add(image.pixel(12, 150))
        self.assertEqual(len(colors), 3)
        window.close()


if __name__ == "__main__":
    unittest.main()
