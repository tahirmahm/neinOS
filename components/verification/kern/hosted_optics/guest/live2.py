import os,sys,time,json,subprocess
from pathlib import Path
out=Path.home()/'kern-optics';d={}
def put(): (out/'live-diagnostic.json').write_text(json.dumps(d,indent=2));os.sync()
directory='/usr/share/neinos-sprint3/settings';sys.path.insert(0,directory)
import services
from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
import launch
original=launch.materials
def monitored():
 t=time.monotonic();state=original();d.setdefault('service_queries',[]).append({'elapsed':time.monotonic()-t,'state':state});put();return state
launch.materials=monitored
orig_layout=launch.control_layout
def pinned(*args,**kw):
 layout=orig_layout(*args,**kw);return dict(layout,pinned=True)
launch.control_layout=pinned
exec_gui=QGuiApplication.exec
def go(*args):
 from PySide6.QtQuick import QQuickWindow
 import threading
 bg=None
 def begin():
  nonlocal bg
  sys.path.insert(0,'/usr/share/neinos-shell')
  from wayfire_ipc import request
  m=Path(__file__).parent
  bg=subprocess.Popen([sys.executable,str(m/'backdrop.py')])
  def capture():
   try:
    for _ in range(100):
     views=request('window-rules/list-views',{},timeout=15)
     back=next((v for v in views if v['title']=='Backdrop calibration'),None)
     front=next((v for v in views if v['app-id']=='org.neinos.ControlCentre'),None)
     if back and front:break
     time.sleep(.5)
    g=front['geometry']; x=g['x']-150;y=g['y']+12
    # Return focus to the already-mapped Control Centre after the new background maps.
    request('window-rules/focus-view',{'id':front['id']},timeout=14)
    d['bounds']=g
    for name,dx in [('live-control',0),('live-control-moved',17)]:
     request('window-rules/configure-view',{'id':back['id'],'geometry':dict(back['geometry'],x=x+dx,y=y)},timeout=14)
     time.sleep(2)
     subprocess.run([str(out/'grim'),str(out/(name+'.png'))],timeout=45,check=True)
    put()
   except: 
    import traceback
    d['capture_error']=traceback.format_exc();put()
   finally:
    if bg.poll() is None:bg.terminate()
  threading.Thread(target=capture,daemon=True).start()
 def read():
  w=next((w for w in QGuiApplication.topLevelWindows() if w.isVisible()),None)
  if not w:return
  row={k:w.property(k) for k in ('filteredChrome','translucentChrome','mode')}
  row.update(alpha_size=w.format().alphaBufferSize(),qa_backend=QQuickWindow.sceneGraphBackend(),actual_face=[])
  for child in w.findChildren(__import__('PySide6.QtCore',fromlist=['QObject']).QObject):
   name=child.metaObject().className()
   if name.startswith('Panel_') and child.property('visible'):
    color=child.property('backgroundColor')
    if color:row['actual_face'].append(color.getRgb())
  d.setdefault('ui',[]).append(row);put()
 for t in (1000,6000,12000,19000):QTimer.singleShot(t,read)
 QTimer.singleShot(13500,begin)
 QTimer.singleShot(60000,QGuiApplication.quit)
 QGuiApplication.exec=exec_gui
 return QGuiApplication.instance().exec()
QGuiApplication.exec=go
os.environ['QT_QUICK_CONTROLS_STYLE']='Basic'
launch.run_ui('control','system')
t=time.monotonic()
process=subprocess.run(['neinos-materials'],capture_output=True,timeout=20);d['direct']={'seconds':time.monotonic()-t,'result':json.loads(process.stdout)};put()
