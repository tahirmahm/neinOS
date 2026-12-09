import os
import subprocess as sp
import sys
import time
import json
from pathlib import Path
sys.path.insert(0,'/usr/share/neinos-shell')
from wayfire_ipc import request
out=Path.home()/'kern-optics'
def views():return request('window-rules/list-views',{},timeout=10)
def find(app):
 for _ in range(90):
  v=next((v for v in views() if v['app-id']==app and v.get('mapped')),None)
  if v:return v
  time.sleep(.5)
 raise RuntimeError(app+' did not map')
def close(app):
 sp.run(['wlrctl','toplevel','close','app_id:'+app],timeout=8)
def frame(name):
 time.sleep(2);sp.run([str(out/'grim'),str(out/(name+'.png'))],timeout=40,check=True)
# Capture the normal shell with first-run setup and the QA terminal out of view.
for v in views():
 if v['app-id'] in ('foot','org.neinos.Setup','thunar'):
  try: request('wm-actions/set-minimized',{'view_id':v['id'],'state':True},timeout=5)
  except (ValueError,OSError):pass
frame('native-desktop')
proc=sp.Popen(['neinos-shell','activate','searchlight'])
try:
 view=find('org.neinos.Searchlight')
 time.sleep(5)
 frame('native-searchlight')
 (out/'searchlight-view.json').write_text(json.dumps({k:view.get(k) for k in ['title','app-id','geometry','id']},indent=2))
finally:close('org.neinos.Searchlight')
