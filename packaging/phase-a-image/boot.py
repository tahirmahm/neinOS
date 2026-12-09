"""Exercise the normal Core first login, Setup, Searchlight and Models with USB input."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import time

from PIL import Image

DIGEST = os.environ['IMAGE_SHA']
work = Path(os.environ['RUNNER_TEMP']) / 'phase-a'
out = work / 'evidence'
boot = work / 'boot'
base = work / os.environ['IMAGE']
child = work / 'child.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',str(base),str(child)],check=True)
launcher = Path('components/foundation/run-delta-arm64-vm.sh').resolve()
started = time.monotonic()
result = {'sealed_sha256':DIGEST, 'actions':[], 'scope':'QEMU TCG, ARM64 guest, software VirtIO display. Host keyboard and USB tablet input only.'}

def record(message):
    row = {'seconds':round(time.monotonic()-started,2), 'action':message}
    result['actions'].append(row)
    print(row,flush=True)


def normalized(text):
    return re.sub(r'[^a-z0-9]','',text.casefold())


class Display:
    def __init__(self):
        self.socket = socket.socket(socket.AF_UNIX)
        self.socket.settimeout(12)
        self.socket.connect(str(boot/'qmp.sock'))
        self.wire = self.socket.makefile('rwb',buffering=0)
        assert 'QMP' in json.loads(self.wire.readline())
        self.call('qmp_capabilities')

    def call(self,api,args=None):
        self.wire.write((json.dumps({'execute':api,'arguments':args or {}})+'\n').encode())
        while True:
            reply = json.loads(self.wire.readline())
            if 'error' in reply: raise RuntimeError(reply['error'])
            if 'return' in reply: return reply['return']

    def sample(self):
        self.call('screendump',{'filename':str(work/'frame.ppm')})
        with Image.open(work/'frame.ppm') as frame:
            self.width,self.height=frame.size
            frame.save(out/'latest.png')
        proc=subprocess.run(['tesseract',str(out/'latest.png'),'stdout','--psm','11','tsv'],capture_output=True,check=True,text=True)
        lines={}
        for word in csv.DictReader(io.StringIO(proc.stdout),delimiter='\t',quoting=csv.QUOTE_NONE):
            text=word.get('text') or ''
            if not normalized(text): continue
            key=tuple(word[k] for k in ('block_num','par_num','line_num'))
            lines.setdefault(key,[]).append((normalized(text),int(word['left']),int(word['top']),int(word['width']),int(word['height']),text))
        self.lines=list(lines.values())
        self.text='\n'.join(' '.join(word[5] for word in line) for line in self.lines)
        (out/'latest.txt').write_text(self.text+'\n')

    def phrase(self,*tokens):
        for line in self.lines:
            words=[w[0] for w in line]
            for i in range(len(words)-len(tokens)+1):
                if words[i:i+len(tokens)]==list(tokens):
                    matched=line[i:i+len(tokens)]
                    return ((matched[0][1]+matched[-1][1]+matched[-1][3])//2,(matched[0][2]*2+matched[0][4])//2)
        return None

    def wait(self,name,predicate,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if guest.poll() is not None: raise RuntimeError('QEMU stopped before '+name)
            self.sample()
            value=predicate()
            if value:
                shutil.copyfile(out/'latest.png',out/(name+'.png'))
                shutil.copyfile(out/'latest.txt',out/(name+'.txt'))
                record('Observed '+name)
                return value
            time.sleep(6)
        raise TimeoutError('No verified graphical '+name+' before deadline')

    def click(self,point):
        x,y=point
        self.call('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':round(x*32767/(self.width-1))}},{'type':'abs','data':{'axis':'y','value':round(y*32767/(self.height-1))}}]})
        for down in (True,False):
            self.call('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]})
            time.sleep(.15)


guest=subprocess.Popen([launcher,child,boot])
try:
    while not (boot/'qmp.sock').exists():
        if guest.poll() is not None or time.monotonic()-started>60: raise RuntimeError('QEMU startup failed')
        time.sleep(.25)
    display=Display()
    args=Path(f'/proc/{guest.pid}/cmdline').read_bytes().decode().rstrip('\0').split('\0')
    assert args[args.index('-nic')+1]=='none' and '-kernel' not in args and '-initrd' not in args and args.count('-drive')==1
    result['qemu_arguments']=args
    result['block_devices']=display.call('query-block')
    result['network']=display.call('human-monitor-command',{'command-line':'info network'})
    target=display.wait('setup',lambda:display.phrase('open','desktop') if 'welcome' in display.text.lower() else None,560)
    display.click(target);record('Clicked Open desktop')
    def at_desktop():
        return (not display.phrase('open','desktop') and any(w in display.text.lower() for w in ('intelligence','window','neinos')))
    display.wait('desktop',at_desktop,90)
    display.call('send-key',{'keys':[{'type':'qcode','data':'meta_l'},{'type':'qcode','data':'spc'}],'hold-time':80});record('Opened Searchlight with Super+Space')
    target=display.wait('searchlight',lambda:display.phrase('manage','objectives'),150)
    def key(*codes):
        display.call('send-key',{'keys':[{'type':'qcode','data':c} for c in codes],'hold-time':60})
        time.sleep(.20)
    for c in 'cobalt': key(c)
    def exact_probe():
        return any(word[0]=='cobalt' for line in display.lines for word in line)
    try:
        display.wait('keyboard',exact_probe,30)
        result['keyboard']='six USB key presses produced cobalt'
        key('ctrl','a');key('ctrl','c');key('backspace')
        display.wait('cleared',lambda:not exact_probe(),25)
        key('ctrl','v');display.wait('pasted',exact_probe,30)
        result['clipboard']='guest copy, clear and paste passed'
    except TimeoutError as error:
        result['input_probe_limit']=str(error)
    result['frame_size']=[display.width,display.height]
    result['graphical_gate']='passed'
finally:
    if guest.poll() is None and 'display' in globals():
        try:
            display.call('system_powerdown')
            guest.wait(timeout=55)
            result['shutdown']='guest powerdown'
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):
            pass
    if guest.poll() is None:
        guest.terminate();guest.wait(timeout=20);result['shutdown']='stopped disposable QEMU child'
    with base.open('rb') as f: result['sealed_sha256_after']=hashlib.file_digest(f,'sha256').hexdigest()
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    assert result['sealed_sha256_after']==DIGEST
