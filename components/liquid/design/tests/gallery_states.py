#!/usr/bin/env python3
"""Exercise the shared controls through a running Qt Quick window."""

import argparse
import json
from pathlib import Path
import sys

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from launch import create_gallery


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, help="directory for sample-window captures")
    args = parser.parse_args()
    app = QGuiApplication([])
    engine, window = create_gallery(app)
    assert QTest.qWaitForWindowExposed(window, 4000), "native window did not appear"
    QTest.qWait(250)

    def control(name):
        item = window.findChild(QQuickItem, name)
        assert item is not None, f"control missing: {name}"
        return item

    def center(item):
        return item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()

    def capture(name):
        if args.capture:
            args.capture.mkdir(parents=True, exist_ok=True)
            image = window.grabWindow()
            assert not image.isNull() and image.save(str(args.capture / f"{name}.png"))

    capture("solid")
    open_button = control("openSample")
    status = control("sampleStatus")
    point = center(open_button)
    QTest.mouseMove(window, point)
    QTest.qWait(120)
    assert open_button.property("hovered")
    capture("hover")
    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert open_button.property("down")
    QTest.qWait(90)
    capture("pressed")
    QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert status.property("kind") == "success"

    control("toggleScheme").forceActiveFocus(Qt.FocusReason.TabFocusReason)
    open_button.forceActiveFocus(Qt.FocusReason.TabFocusReason)
    QTest.qWait(30)
    assert open_button.property("visualFocus")
    capture("focus")
    QTest.keyClick(window, Qt.Key.Key_Space)
    assert status.property("kind") == "success"

    def click(name):
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center(control(name)))

    assert not control("disabledSample").isEnabled()
    click("disabledSample")
    assert status.property("kind") == "success"
    click("approveSample")
    assert status.property("text") == "Gallery change approved."
    click("busySample")
    assert control("busySample").property("busy") and not control("busySample").isEnabled()
    assert status.property("kind") == "busy"
    capture("busy")
    QTest.qWait(1300)
    assert not control("busySample").property("busy") and control("busySample").isEnabled()
    assert status.property("kind") == "error"
    capture("error")

    starting_color = window.color()
    click("toggleScheme")
    assert window.color() != starting_color
    QTest.qWait(150)
    capture("alternate-scheme")
    motion = control("motionSwitch")
    before = motion.property("checked")
    click("toggleMotion")
    assert motion.property("checked") != before

    preview = control("materialPreview")
    selector = control("materialSelector")
    graphics = preview.property("effectsAvailable")
    assert selector.property("count") == (3 if graphics else 1)
    if graphics:
        for index, name in ((1, "frost"), (2, "liquid")):
            selector.setProperty("currentIndex", index)
            QTest.qWait(400)
            assert preview.property("isSampled")
            capture(name)
    else:
        assert preview.property("profile") == "Solid" and not preview.property("isSampled")
    print(json.dumps({
        "platform": app.platformName(),
        "devicePixelRatio": window.devicePixelRatio(),
        "graphicsSamples": graphics,
        "width": window.width(),
        "height": window.height(),
        "passed": ["normal", "hover", "pressed", "focus", "disabled", "approval", "busy", "error", "scheme", "motion", "material-disclosure"],
    }))
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
