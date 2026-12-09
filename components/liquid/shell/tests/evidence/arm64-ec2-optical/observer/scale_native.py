"""Activate the installed native scale picker, inspect its real dialog, then revert."""
import json,os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,'/usr/share/neinos-sprint3/settings')
os.environ.setdefault('QT_QUICK_CONTROLS_STYLE','Basic')
from PySide6.QtCore import QTimer,Qt,QPointF
from PySide6.QtGui import QGuiApplication,QAccessible
from PySide6.QtQuick import QQuickWindow
from PySide6.QtCore import QEvent
from PySide6.QtGui import QKeyEvent,QMouseEvent
def key_click(window,key):
    for kind in (QEvent.KeyPress,QEvent.KeyRelease):
        QGuiApplication.sendEvent(window,QKeyEvent(kind,key,Qt.NoModifier))
def mouse_click(window,pos):
    for kind,buttons in ((QEvent.MouseButtonPress,Qt.LeftButton),(QEvent.MouseButtonRelease,Qt.NoButton)):
        pt=QPointF(pos)
        event=QMouseEvent(kind,pt,QPointF(window.mapToGlobal(pos)),Qt.LeftButton,buttons,Qt.NoModifier)
        QGuiApplication.sendEvent(window,event)

from shiboken6 import getCppPointer,wrapInstance
import launch
out=Path.home()/'kern-optics'
d={};started=time.monotonic();clicked=False
def save(): (out/'scale.json').write_text(json.dumps(d,indent=2));os.sync()
def walk(w):
 yield w
 for child in w.childItems():yield from walk(child)
def child(w,label):
 for c in walk(w.contentItem()):
  if not c.isVisible():continue
  i=QAccessible.queryAccessibleInterface(c)
  if i and i.text(QAccessible.Text.Name)==label:return c
def outputs():return json.loads(subprocess.check_output(['wlr-randr','--json'],timeout=12))
def observe():
 global clicked
 wins=[wrapInstance(getCppPointer(w)[0],QQuickWindow) for w in QGuiApplication.topLevelWindows() if w.isVisible()]
 if time.monotonic()-started>140:d['timeout']=True;save();QGuiApplication.quit();return
 try:
  if not clicked:
   for win in wins:
    picker=child(win,'Display scale')
    if picker is None or picker.property('count')<3:continue
    d['before']=outputs();d['request']='normal native floating Settings, 100 to 150 percent';d['initial_geometry']=win.geometry().getRect();save()
    picker.forceActiveFocus()
    for key in [Qt.Key_Space,Qt.Key_Home,Qt.Key_Down,Qt.Key_Down,Qt.Key_Enter]:key_click(win,key)
    clicked=True;break
  elif 'confirm' not in d:
   for win in wins:
    button=child(win,'Revert')
    if button is None:continue
    d['confirm']=outputs();d['dialog_geometry']=win.geometry().getRect();save()
    spath=str(out/'scale-preview.png')
    subprocess.run([str(out/'grim'),spath],check=True,timeout=12)
    mouse_click(win,pos=button.mapToScene(QPointF(button.width()/2,button.height()/2)).toPoint())
    break
  else:
   d['after']=outputs()
   if d['after'][0]['scale']==d['before'][0]['scale']:save();QGuiApplication.quit()
 except Exception as e:d['error']=repr(e);save();QGuiApplication.quit()
real_exec=QGuiApplication.exec
def go(*args):
 QGuiApplication.exec=real_exec
 timer=QTimer();timer.setInterval(500);timer.timeout.connect(observe);timer.start()
 return QGuiApplication.instance().exec()
QGuiApplication.exec=go
launch.run_ui('settings','display')
