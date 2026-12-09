import json,time,statistics
from PySide6.QtCore import QUrl,QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
app=QGuiApplication([]); engine=QQmlApplicationEngine()
engine.loadData(b'''import QtQuick
import QtQuick.Window
Window { width: 400; height: 240; visible:true
Rectangle { width:36;height:36; color:"steelblue"; NumberAnimation on x { from:0;to:350;duration:1100;loops:Animation.Infinite } } }''')
frames=[]; engine.rootObjects()[0].frameSwapped.connect(lambda: frames.append(time.monotonic()))
QTimer.singleShot(2300,app.quit);app.exec()
intervals=[round((b-a)*1000,3) for a,b in zip(frames,frames[1:])][3:]
print(json.dumps(dict(profile='headless labwc, pixman, Qt Quick software; frameSwapped intervals, excludes first three',count=len(intervals),intervals_ms=intervals,median_ms=statistics.median(intervals),max_ms=max(intervals))))
