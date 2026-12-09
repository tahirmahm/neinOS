"""Read-only compositor queries and a separate native test toplevel in this disposable guest."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess as sp
import sys
import time
import traceback

out=Path.home()/'kern-optics'
out.mkdir(exist_ok=True)
media=Path(__file__).resolve().parent
result={}
children=[]
def save():
    (out/'results.json').write_text(json.dumps(result, indent=2)+'\n')
def cmd(args, limit=9):
    try:
        proc=sp.run(args, capture_output=True, text=True, timeout=limit)
        return {'status':proc.returncode,'out':proc.stdout[-28000:],'err':proc.stderr[-1800:]}
    except Exception as e:
        return {'error':repr(e)}
def sha(p):
    with open(p,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def start(args):
    with (out/'clients.log').open('a') as log:
        proc=sp.Popen(args,stdin=sp.DEVNULL,stdout=log,stderr=log)
    children.append(proc)
    return proc
def wait_for(fn, timeout=65):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        val=fn()
        if val:return val
        time.sleep(.45)
    raise RuntimeError('Timed out waiting for '+str(fn))
def stop(proc):
    if proc.poll() is None: proc.terminate();proc.wait(timeout=10)

sys.path.insert(0,'/usr/share/neinos-shell')
sys.path.insert(0,'/usr/share/neinos-sprint3/materials')
import wayfire_ipc as ipc
import wayfire_profile
def req(method,payload={}):
    return ipc.request(method,payload,timeout=12)
def views():return req('window-rules/list-views')
def named(k):return next((v for v in views() if v['app-id']==k and v.get('mapped')),None)
def titled(t):return next((v for v in views() if v['title']==t and v.get('mapped')),None)
def show(v):
    return {k:v.get(k) for k in ('id','title','app-id','geometry','layer','mapped','role')}
def snapshot():
    return dict(live=wayfire_profile.snapshot(os.getenv('WAYFIRE_SOCKET')), material=cmd(['neinos-materials']), views=[show(v) for v in views()])
def move(v,x,y):
    geo=dict(v['geometry'],x=x,y=y)
    req('window-rules/configure-view',{'id':v['id'],'geometry':geo})
    v=wait_for(lambda:next((u for u in views() if u['id']==v['id'] and u['geometry']['x']==x and u['geometry']['y']==y),False))
    return show(v)
def capture(name):
    time.sleep(.85)
    path=out/(name+'.png')
    res=cmd([str(grim),str(path)], 45)
    if res.get('status')!=0:raise ValueError(res)
    result.setdefault('captures',{})[name]=dict(bytes=path.stat().st_size,sha256=sha(path))
    save()
grim=shutil.which('grim') or out/'grim'
def save():
    (out/'repeat.json').write_text(json.dumps(result,indent=2)+'\n')
def settle(g):
    zone=f"{g['x']},{g['y']} {g['width']}x{g['height']}"
    old=None;stable=0
    time.sleep(8)
    for i in range(16):
        probe=out/'stable.ppm'
        stat=cmd([str(grim),'-g',zone,'-t','ppm',str(probe)],30)
        if stat.get('status')!=0: raise ValueError(stat)
        digest=sha(probe);stable=stable+1 if old==digest else 0;old=digest
        if stable==2:return i+1
        time.sleep(1.0)
    return 0
try:
    result['before']=snapshot();save()
    backproc=start([sys.executable,str(media/'backdrop.py')]);back=wait_for(lambda:titled('Backdrop calibration'))
    control=start(['neinos-system','control']); native=wait_for(lambda:named('org.neinos.ControlCentre'))
    def upper():
        v=named('org.neinos.ControlCentre')
        return v if v and v['geometry']['y']<85 else False
    g=wait_for(upper)['geometry']
    x,y=g['x']-150,g['y']+12
    move(back,x,y)
    result['control_stable_captures']=settle(g);result['control_live']=snapshot()
    capture('settled-control');move(back,x+17,y);capture('settled-control-moved')
    stop(control)
    dock=named('neinos-dock'); dg=dock['geometry']
    x,y=dg['x']-34,dg['y']-120
    result['dock_before']=move(back,x,y);result['dock_stable_captures']=settle(dg)
    capture('real-dock');result['dock_after']=move(back,x+17,y);capture('real-dock-moved')
    stop(backproc);save()
except Exception:result['failure']=traceback.format_exc();save()
finally:
    for child in reversed(children):
        if child.poll() is None:
            try:stop(child)
            except Exception:pass
    os.sync()
