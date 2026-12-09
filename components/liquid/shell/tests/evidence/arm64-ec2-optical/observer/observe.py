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
def run():
    global grim
    grim=shutil.which('grim')
    if not grim:
        grim=out/'grim';shutil.copyfile(media/'grim',grim);grim.chmod(0o700)
    result.update(observer_grim=dict(path=str(grim),sha256=sha(grim)),
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        cmdline=Path('/proc/cmdline').read_text().strip(),mem=Path('/proc/meminfo').read_text().splitlines()[:3],
        cpu=os.cpu_count(),interfaces=os.listdir('/sys/class/net'),variables={k:os.getenv(k) for k in ('WAYFIRE_SOCKET','NEINOS_COMPOSITOR','WAYLAND_DISPLAY','XDG_SESSION_TYPE','WLR_RENDERER')},
        outputs=cmd(['wlr-randr','--json']),profile=cmd(['neinos-materials']),drm=sorted(str(p) for p in Path('/dev/dri').glob('*')),
        session_log=(Path.home()/'.local/state/neinos-shell/session.log').read_text()[-16000:],
        pci=cmd(['lspci','-nnk']),driver=cmd(['sh','-c','for dev in /sys/class/drm/card[0-9]/device/driver /sys/class/drm/renderD*/device/driver; do readlink -f "$dev"; done']),
        drm_journal=cmd(['journalctl','--boot','--no-pager','-g','virgl|GLES|OpenGL|renderer|EGL|virtio_gpu|Wayfire mapped'],20))
    save()
    result['rendernode_egl']=cmd([sys.executable,str(media/'renderer.py')],22);save()
    capture('desktop-initial')
    if not os.getenv('WAYFIRE_SOCKET'):raise RuntimeError('No packaged Wayfire IPC in session')
    with ipc.connection() as (sock,_):pid=ipc.peer_pid(sock)
    process=Path('/proc')/str(pid)
    paths={line.split()[-1] for line in (process/'maps').read_text().splitlines() if 'r-xp' in line and '/' in line}
    result['peer']=dict(pid=pid,exe=os.readlink(process/'exe'),cmdline=(process/'cmdline').read_bytes().decode().replace(chr(0),' '),
        libraries={p:sha(p) for p in sorted(paths) if any(s in p for s in ('libblur.so','wayfire-blur-base','libGLES','libEGL','libwlroots','virtio_gpu','libgallium','swrast_dri','virgl','wayfire-0.9'))})
    result['baseline']=snapshot();save()
    backdrop=start([sys.executable,str(media/'backdrop.py')]); back=wait_for(lambda:titled('Backdrop calibration'))
    panel=start([sys.executable,str(media/'layer.py')])
    cal=wait_for(lambda:next((u for u in views() if u['app-id']=='neinos-panel' and u['geometry']['width']==440),False))
    g=cal['geometry']; x=g['x']-160;y=g['y']-115
    result.update(calibration_geometry=g,backdrop_before=move(back,x,y));save()
    for profile in ('Translucent','Frost','Liquid'):
        mode=profile.lower()
        ipc.set_material(profile)
        result.setdefault('modes',{})[mode]=snapshot()
        move(back,x,y);capture(mode)
        move(back,x+17,y);capture(mode+'-moved')
    stop(panel)
    ipc.set_material('Auto')
    control=start(['neinos-system','control']); native=wait_for(lambda:named('org.neinos.ControlCentre'))
    def upper():
        v=named('org.neinos.ControlCentre')
        if not v:return False
        return v if v['geometry']['y']<85 else False
    native=wait_for(upper)
    n=native['geometry']; x=n['x']-150;y=n['y']+12
    result['native_control']=show(native)
    result['native_backdrop_before']=move(back,x,y);capture('control-before')
    result['native_backdrop_after']=move(back,x+17,y);capture('control-after');save()
    stop(control);stop(backdrop)
    # Restore the normal workspace after this bounded calibration.
    result['finished']=True;save()
try:
    run()
except Exception:
    result['failure']=traceback.format_exc();save()
finally:
    for p in reversed(children):
        if p.poll() is None:
            try:stop(p)
            except Exception:pass
    if os.getenv('WAYFIRE_SOCKET'):
        try:ipc.set_material('Auto')
        except Exception:pass
    os.sync()
