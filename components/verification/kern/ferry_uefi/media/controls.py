"""Send real key, text and pointer events to the installed native Qt controls."""
import math
import time
from pathlib import Path
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QInputMethodEvent, QKeyEvent, QMouseEvent

OUT = Path.home() / "ferry-qa"

def walk(item):
    yield item
    for child in item.childItems():
        yield from walk(child)


class Trial:
    def __init__(self, app, window, bridge):
        self.app, self.window, self.bridge = app, window, bridge

    def wait(self, test, seconds=10):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.app.processEvents()
            if self.bridge.error:
                raise RuntimeError(self.bridge.error[:240])
            if test():
                return
            time.sleep(0.02)
        raise TimeoutError("Timed out waiting for the installed Searchlight control")

    def find(self, key, *, by_text=False):
        for item in walk(self.window.contentItem()):
            if item.isVisible() and (item.property("text") if by_text else item.objectName()) == key:
                return item
        raise ValueError(f"Native control missing: {key}")

    def click(self, name, *, by_text=False):
        item = self.find(name, by_text=by_text)
        assert item.isEnabled(), "Disabled native control"
        point = item.mapToScene(QPointF(item.width()/2, item.height()/2))
        assert 0 <= point.x() < self.window.width() and 0 <= point.y() < self.window.height()
        global_point = QPointF(self.window.mapToGlobal(point.toPoint()))
        for event, buttons in ((QEvent.MouseButtonPress, Qt.LeftButton), (QEvent.MouseButtonRelease, Qt.NoButton)):
            mouse = QMouseEvent(event, point, global_point, Qt.LeftButton, buttons, Qt.NoModifier)
            self.app.sendEvent(self.window, mouse)
        self.app.processEvents()

    def enter(self, name, text):
        field = self.find(name)
        field.forceActiveFocus()
        for event in (QEvent.KeyPress, QEvent.KeyRelease):
            self.app.sendEvent(field, QKeyEvent(event, Qt.Key_A, Qt.ControlModifier))
        data = QInputMethodEvent()
        data.setCommitString(text)
        self.app.sendEvent(field, data)
        self.app.processEvents()
        assert field.property("text") == text, "Qt editable field differs from submitted input"

    def frame(self, name):
        self.app.processEvents()
        capture = self.window.grabWindow()
        if not capture.isNull():
            capture.save(str(OUT / (name + ".png")))

    def verify_number(self, key, expected, report):
        stored = self.bridge.record["results"][key]
        visible = self.find("workspaceResult_" + key).property("text")
        assert type(stored) in (float, int) and math.isfinite(stored)
        rendered = float(visible)
        report["oracle"].append({"expected": expected, "rendered": rendered, "stored": stored})
        assert rendered == stored == expected, "Generated arithmetic disagrees with the preregistered oracle"

    def edit(self, field, value):
        self.enter("workspaceInput_" + field, str(value))
        self.click("applyButton")
        self.wait(lambda: not self.bridge.working)
        assert self.bridge.record["values"][field] == value


