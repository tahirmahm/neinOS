import os,subprocess,sys
from pathlib import Path
media=Path(__file__).parent
out=Path.home()/'kern-optics';out.mkdir(exist_ok=True)
for task in ('observe.py','repeat.py','preview2.py','scenes.py','scale.py'):
 with (out/'suite.log').open('a') as log:
  print('START',task,file=log,flush=True)
  try:
   code=subprocess.run([sys.executable,str(media/task)],cwd=Path.home(),stdin=subprocess.DEVNULL,stdout=log,stderr=log,timeout=420).returncode
  except Exception as error:code=repr(error)
  print('FINISH',task,code,file=log,flush=True)
 os.sync()
(out/'done').write_text('complete\n')
os.sync()
