"""Measure one reversible high-density virtual-output scene."""
import json,os,shutil,subprocess as sp,sys,time
from pathlib import Path
out=Path.home()/'kern-optics';result={}
def run(args,t=25):
 p=sp.run(args,text=True,capture_output=True,timeout=t);return {'status':p.returncode,'out':p.stdout,'err':p.stderr}
def output():
 return next(x for x in json.loads(run(['wlr-randr','--json'])['out']) if x.get('enabled'))
def current(o):return next(m for m in o['modes'] if m.get('current'))
def formatted(m):return f"{m['width']}x{m['height']}@{m['refresh']:.3f}Hz"
def write():
 (out/'retina.json').write_text(json.dumps(result,indent=2));os.sync()
o=output();prev=current(o);g=['wlr-randr','--output',o['name']]
restore=g+['--mode',formatted(prev),'--scale',str(o['scale'])]
m=next((m for m in o['modes'] if (m['width'],m['height'])==(2560,1600)),None)
result.update(before={'mode':prev,'scale':o['scale']},advertised_2560_1600=m,output=o['name'])
target=g+(['--mode',formatted(m)] if m else ['--custom-mode','2560x1600@60Hz'])+['--scale','2']
result['request']=target
# This is an isolated virtual machine. Never apply a test mode to physical outputs.
if not o['name'].startswith('Virtual-'):result['skip']='Unrecognized virtual output';write();raise SystemExit
watch=sp.Popen([sys.executable,'-c','import subprocess,sys,time;time.sleep(100);subprocess.run(sys.argv[1:])',*restore],start_new_session=True)
try:
 result['dry_run']=run(['wlr-randr','--dryrun',*target[1:]])
 if result['dry_run']['status']:
  result['skip']='The virtual compositor rejected the output test';write();raise SystemExit
 result['apply']=run(target)
 time.sleep(2);actual=output();result['actual']={'mode':current(actual),'scale':actual['scale']}
 if (current(actual)['width'], current(actual)['height'],float(actual['scale']))!=(2560,1600,2):result['skip']='Applied output differed from requested geometry';write();raise SystemExit
 sys.path.insert(0,'/usr/share/neinos-shell')
 from wayfire_ipc import request
 sp.Popen(['neinos-shell','activate','searchlight'])
 for _ in range(90):
  layer=next((v for v in request('window-rules/list-views',{},timeout=15) if v.get('mapped') and v['app-id']=='org.neinos.Searchlight'),None)
  if layer:break
  time.sleep(.5)
 if layer is None:raise RuntimeError('No native Searchlight window')
 result['window']={k:layer[k] for k in ('title','app-id','geometry')}
 result['qt']=run([sys.executable,'-c','import json;from PySide6.QtGui import QGuiApplication as A;a=A([]);s=a.primaryScreen();print(json.dumps([s.geometry().getRect(),s.devicePixelRatio(),a.platformName()]))'])
 time.sleep(2);result['capture']=run([shutil.which('grim') or str(out/'grim'),str(out/'retina-searchlight.png')],45);write()
finally:
 result['restore']=run(restore)
 time.sleep(.5);o=output();result['after']={'mode':current(o),'scale':o['scale']}
 if result['restore']['status']==0:watch.terminate()
 write()
