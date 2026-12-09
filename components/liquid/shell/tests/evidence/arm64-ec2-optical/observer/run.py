from pathlib import Path
import os,subprocess,sys
media=Path(__file__).parent
out=Path.home()/'kern-optics';out.mkdir(exist_ok=True)
for name in ['observe.py','repeat.py','preview2.py','scenes.py','scale.py','retina.py']:
    with (out/'suite.log').open('a') as log:
        proc=subprocess.run([sys.executable,str(media/name)],cwd=Path.home(),stdin=subprocess.DEVNULL,stdout=log,stderr=log)
        print(name,proc.returncode,file=log)
    os.sync()
(out/'done').write_text('complete\n')
os.sync()
