"""Activate the requested visible button in the installed Settings Qt window."""
import json
from pathlib import Path
import runpy
import sys
import time
from PySide6.QtCore import QEvent, QPointF, QTimer, Qt
from PySide6.QtGui import QGuiApplication, QMouseEvent
from PySide6.QtQuick import QQuickWindow
from PySide6.QtQml import QQmlEngine

action = sys.argv[1]
label = {'keep': 'Keep changes', 'revert': 'Revert'}[action]
log = open(Path.home() / ('qa-activation-' + action + '.jsonl'), 'a', buffering=1)
entry = Path('/usr/share/neinos-sprint3/settings/launch.py')
sys.path[:0] = [str(entry.parent), str(entry.parent.parent / 'runtime')]
actual_exec = QGuiApplication.exec

def walk(item):
    yield item
    for child in item.childItems():
        yield from walk(child)

def start():
    app = QGuiApplication.instance()
    window = next(w for w in app.topLevelWindows() if isinstance(w, QQuickWindow))
    ctrl = QQmlEngine.contextForObject(window).contextProperty('settings')
    def info(event, **values):
        print(json.dumps({'event': event, 'at': time.time(), **values}, default=str),file=log)
    ctrl.previewChanged.connect(lambda: info('preview', data=ctrl.property('preview')))
    ctrl.noticeChanged.connect(lambda: info('notice', data=ctrl.property('notice')))
    ctrl.scalePreviewFinished.connect(lambda kept: info('finished', kept=kept))
    info('launched', display=window.screen().geometry().getRect())
    timer = QTimer(window)
    timer.setInterval(100)
    def observe():
        if not ctrl.property('preview').get('token'):
            return
        for item in walk(window.contentItem()):
            if (not item.isVisible() or not item.isEnabled() or item.property('text') != label
                or item.metaObject().indexOfProperty('pressed') < 0):
                continue
            center = item.mapToScene(QPointF(item.width()/2, item.height()/2))
            if not (0 <= center.x() < window.width() and 0 <= center.y() < window.height()):
                continue
            timer.stop()
            print(json.dumps({'button': label, 'position': [center.x(), center.y()],
                              'window': [window.width(),window.height()],
                              'screen': window.screen().geometry().getRect(),
                              'dpr': window.devicePixelRatio(), 'utc_unix': time.time()}), file=log)
            global_position = QPointF(window.mapToGlobal(center.toPoint()))
            for kind, buttons in ((QEvent.MouseButtonPress, Qt.LeftButton),
                                  (QEvent.MouseButtonRelease, Qt.NoButton)):
                event = QMouseEvent(kind, center, global_position, Qt.LeftButton, buttons, Qt.NoModifier)
                QGuiApplication.sendEvent(window, event)
            return
    timer.timeout.connect(observe)
    timer.start()
    return actual_exec()

QGuiApplication.exec = staticmethod(start)
sys.argv = [str(entry), 'settings', 'display']
runpy.run_path(str(entry),run_name='__main__')
