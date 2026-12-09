"""Capture live native desktop and upstream Files with the packaged action adapters."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import time
sys.path.insert(0,'/usr/share/neinos-shell')
from wayfire_ipc import request
out=Path.home()/'kern-optics'
result={}
def command(*args):
    return sp.run(list(args),capture_output=True,timeout=20,text=True)
def windows():
    return request('window-rules/list-views',{},timeout=15)
def wait_for(app):
    for _ in range(90):
        v=next((v for v in windows() if v['app-id']==app and v.get('mapped')),None)
        if v:return v
        time.sleep(.5)
    raise RuntimeError(app+' did not map')
def capture(name):
    time.sleep(3)
    path=out/(name+'.png')
    res=command(str(out/'grim'),str(path));res.check_returncode()
    result[name]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                  'views':[{k:v.get(k) for k in ('app-id','title','geometry','minimized','mapped')} for v in windows()]}
    (out/'compositions.json').write_text(json.dumps(result,indent=2));os.sync()
def close(app):
    command('wlrctl','toplevel','close','app_id:'+app)
def hide(app):
    command('wlrctl','toplevel','minimize','app_id:'+app)
def launch(*args):
    return sp.Popen(list(args),stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,start_new_session=True)
try:
    for app in ('org.neinos.Searchlight','org.neinos.ControlCentre','org.neinos.Settings'):
        close(app)
    for app in ('foot','org.neinos.Setup','thunar'):
        hide(app)
    capture('clean-desktop')
    launch('neinos-system','control')
    wait_for('org.neinos.ControlCentre')
    capture('clean-control')
    close('org.neinos.ControlCentre')
    launch('neinos-shell','activate','searchlight')
    wait_for('org.neinos.Searchlight')
    capture('clean-searchlight')
    close('org.neinos.Searchlight')
    launch('neinos-shell','open','files')
    wait_for('thunar')
    command('dbus-send','--session','--print-reply','--dest=org.freedesktop.FileManager1','/org/freedesktop/FileManager1','org.freedesktop.FileManager1.ShowFolders','array:string:'+Path.home().as_uri(),'string:')
    time.sleep(2)
    launch('neinos-system','control')
    wait_for('org.neinos.ControlCentre')
    capture('clean-files-control')
    close('org.neinos.ControlCentre')
    for app in ('thunar',):hide(app)
    launch('neinos-system','settings')
    wait_for('org.neinos.Settings')
    capture('clean-settings')
    close('org.neinos.Settings')
except Exception:
    import traceback
    result['failure']=traceback.format_exc()
finally:
    (out/'compositions.json').write_text(json.dumps(result,indent=2))
    (out/'compositions-done').touch();os.sync()
