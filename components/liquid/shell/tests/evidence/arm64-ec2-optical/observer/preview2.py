"""Exercise Thunar's existing standalone image preview in this disposable account."""
import hashlib, json, os, shutil, subprocess as sp, sys, time
from pathlib import Path
out=Path.home()/'kern-optics';out.mkdir(exist_ok=True)
source=Path('/usr/share/neinos-sprint3/design/kern-alpine.png')
tmp=Path.home()/'Pictures'/'KERN alpine preview.png'
shutil.copyfile(source,tmp)
def call(*args):
 try:
  r=sp.run(list(args),capture_output=True,text=True,timeout=40);return [r.returncode,r.stdout.strip(),r.stderr.strip()]
 except Exception as e:return [1,'',repr(e)]
def xf(*args):return call('xfconf-query','-c','thunar',*args)
results={'image_sha256':hashlib.sha256(tmp.read_bytes()).hexdigest()}
props={'/misc-image-preview-mode':('string','THUNAR_IMAGE_PREVIEW_MODE_STANDALONE'),'/last-image-preview-visible':('bool','true')}
old={k:xf('-p',k) for k in props}
try:
 results['prior']=old
 for k,(typ,v) in props.items():
  xf('-p',k,'-s',v) if old[k][0]==0 else xf('-p',k,'--create','-t',typ,'-s',v)
 results['after']={k:xf('-p',k) for k in props}
 env=dict(os.environ,GTK_THEME='KernFiles',XDG_DATA_DIRS='/usr/share/neinos-shell/file-data:/usr/share/neinos-shell:'+os.getenv('XDG_DATA_DIRS','/usr/local/share:/usr/share'))
 proc=sp.Popen(['neinos-shell','open','files'],env=env,stdout=sp.DEVNULL,stderr=open(out/'thunar-preview.log','a'))
 sys.path.insert(0,'/usr/share/neinos-shell')
 from wayfire_ipc import request
 def files():
  return [v for v in request('window-rules/list-views',{},timeout=12) if v.get('mapped') and v.get('app-id')=='thunar']
 for _ in range(80):
  if files():break
  time.sleep(.5)
 results['show']=call('dbus-send','--session','--print-reply','--dest=org.freedesktop.FileManager1','/org/freedesktop/FileManager1','org.freedesktop.FileManager1.ShowItems','array:string:'+tmp.as_uri(),'string:')
 results['thumbnailer']=call('dpkg-query','-W','tumbler')
 for _ in range(100):
  if any('Pictures' in v['title'] for v in files()):break
  time.sleep(.5)
 pictures=next((v for v in files() if 'Pictures' in v['title']),None)
 if not pictures:raise RuntimeError('Pictures did not map')
 results['presentation']=request('window-rules/focus-view',{'id':pictures['id']},timeout=12)
 results['thumbnailer']=call('dpkg-query','-W','-f=${Status} ${Version}','tumbler')
 # Thunar requests a normal freedesktop XXL thumbnail after the real selection.
 import hashlib
 base=Path(os.environ.get('XDG_CACHE_HOME') or Path.home()/'.cache')/'thumbnails'
 cached=base/'xx-large'/(hashlib.md5(tmp.as_uri().encode(),usedforsecurity=False).hexdigest()+'.png')
 for _ in range(90):
  if cached.exists():break
  time.sleep(.6)
 results['cache']={'path':str(cached),'exists':cached.exists(),'bytes':cached.stat().st_size if cached.exists() else 0}
 time.sleep(1)
 results['views']=[(v['title'],v['geometry']) for v in files()]
 grim=shutil.which('grim') or str(out/'grim')
 results['capture']=call(grim,str(out/'files-preview-final.png'))

except Exception:
 import traceback
 results['failure']=traceback.format_exc()
finally:
 for k,r in old.items():
  if r[0]==0:xf('-p',k,'-s',r[1])
  else:xf('-p',k,'--reset')
 results['restored']={k:xf('-p',k) for k in props}
 (out/'preview-final.json').write_text(json.dumps(results,indent=2))
 os.sync()
