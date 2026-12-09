"""Drive normal desktop controls in a sealed UEFI guest through USB and read-only observations."""
import csv
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import re
import secrets
import socket
import string
import subprocess as sp
import sys
import threading
import time
from PIL import Image

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'ferry_uefi'))
from qmp import QMP

run=Path(os.environ['RUNNER_TEMP'])/'desktop'
out=run/'evidence'
boot=run/'boot'
base=run/'neinos-0.4-kern-complete-arm64-ec2.qcow2'
sha='aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59'
original=b'Harbor field notes\nTide table checked at seven.\n'
extra='Dock lamps verified.'
edited=original+extra.encode()+b'\n'
def digest(b): return hashlib.sha256(b).hexdigest()
def image_hash():
    with base.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
assert image_hash()==sha and base.stat().st_size==2239758336
observations=[]
traffic=[]
started=time.monotonic()
def elapsed(): return round(time.monotonic()-started,2)
report={'scope':'UEFI boot, four ARM64 vCPUs, 4 GiB, software VirtIO graphics; isolated fixture-only SLIRP forwarding',
        'sealed_before':sha,'fixture_sha256':digest(original),'edited_sha256':digest(edited),'stages':{},'actions':[]}
def save():
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
def note(event):
    report['actions'].append([elapsed(),event]); print(event,flush=True)
def latest(): return observations[-1] if observations else {}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,body,mime='text/html',**headers):
        self.send_response(status);self.send_header('Content-Type',mime)
        for k,v in headers.items(): self.send_header(k,v)
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        traffic.append({'seconds':elapsed(),'path':self.path,'agent':self.headers.get('User-Agent','')[:240]})
        if self.path=='/':
            self.reply(200,b'<!DOCTYPE html><title>Harbor field office</title><h1>Harbor field office</h1><p>Local network fixture. Dispatch 47.</p><a href="/download" download="harbor-notes.txt">Download field notes</a>')
        elif self.path=='/download':
            self.reply(200,original,'text/plain',**{'Content-Disposition':'attachment; filename="harbor-notes.txt"'})
        else: self.reply(404,b'')
    def do_POST(self):
        n=int(self.headers.get('Content-Length',0))
        if self.path!='/probe' or not 1<=n<=16000: return self.reply(400,b'')
        row=json.loads(self.rfile.read(n));row['host_seconds']=elapsed();observations.append(row)
        self.reply(200,b'ok','text/plain')
server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
def wait(test,seconds,message):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        result=test()
        if result: return result
        if proc.poll() is not None: raise RuntimeError('QEMU stopped')
        time.sleep(1)
    raise TimeoutError(message)
def frame(name):
    ppm=run/'frame.ppm';q.call('screendump',{'filename':str(ppm)})
    with Image.open(ppm) as im: im.save(out/(name+'.png'))
    return out/(name+'.png')
def scan():
    pic=frame('latest')
    payload=sp.run(['tesseract',str(pic),'stdout','--psm','11','tsv'],capture_output=True,check=True,text=True).stdout
    lines={}
    for word in csv.DictReader(io.StringIO(payload),delimiter='\t',quoting=csv.QUOTE_NONE):
        if not (word.get('text') or '').strip(): continue
        key=tuple(word[k] for k in ('block_num','par_num','line_num'))
        lines.setdefault(key,[]).append(word)
    return list(lines.values())
def find_line(needle):
    for line in scan():
        text=' '.join(w['text'] for w in line)
        if re.search(needle,text,re.I):
            return sum(int(line[0]['left']) for _ in [0])+(int(line[-1]['left'])+int(line[-1]['width'])-int(line[0]['left']))//2,int(line[0]['top'])+int(line[0]['height'])//2
    return None
def click(point):
    with Image.open(out/'latest.png') as im: w,h=im.size
    x,y=point
    q.call('input-send-event',{'events':[{'type':'abs','data':{'axis':axis,'value':round(val*32767/(side-1))}} for axis,val,side in [('x',x,w),('y',y,h)]]})
    for down in (True,False):
        q.call('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]});time.sleep(.12)
def press(*keys):
    q.call('send-key',{'keys':[{'type':'qcode','data':k} for k in keys],'hold-time':80});time.sleep(.28)
def type_text(value):
    keys={' ':('spc',),'/':('slash',),'.':('dot',),'-':('minus',),':':('shift','semicolon'),';':('semicolon',),
          '&':('shift','7'),'@':('shift','2'),'%':('shift','5'),'_':('shift','minus'),'>':('shift','dot')}
    for c in value:
        sequence=keys.get(c,('shift',c.lower()) if c.isupper() else (c,))
        q.key(*sequence);time.sleep(.08)
def in_win(label,seconds=50):
    return wait(lambda:label.casefold() in latest().get('active','').casefold(),seconds,'Window did not receive focus: '+label)
def app_search(term,label):
    press('meta_l','spc');in_win('Searchlight',55);time.sleep(1);press('ctrl','a');type_text(term);time.sleep(3)
    frame('search-'+term);press('ret');in_win(label,110)
def location(text):
    press('ctrl','l');time.sleep(.5);type_text(text);press('ret')
def checkpoint(name):
    data=dict(latest());report['stages'].setdefault(name,{})['observation']=data
    frame(name);save()
def task(name,fn):
    try:
        fn();report['stages'].setdefault(name,{})['passed']=True;note('Passed '+name)
    except Exception as e:
        report['stages'].setdefault(name,{}).update(passed=False,error=str(e))
        note('Observed failure in '+name+' — '+str(e))
        checkpoint(name+'-failure')
    save()
def shown_value(path,sha_wanted):
    return latest().get('files',{}).get(path,{}).get('sha256')==sha_wanted

def browse():
    app_search('Browser','Firefox')
    location('http://10.0.2.100:8080/')
    wait(lambda:any(x['path']=='/' and 'Firefox/' in x['agent'] for x in traffic) and 'harbor field office' in latest().get('active','').lower(),125,'Fixture was not loaded by the visible Firefox window')
    wait(lambda:find_line('Dispatch 47|Harbor field office'),40,'Fixture was not visible')
    checkpoint('firefox-browse')
def download():
    button=wait(lambda:find_line('Download field notes'),45,'Browser download link not visible')
    click(button)
    wait(lambda:shown_value('Downloads/harbor-notes.txt',digest(original)),90,'Firefox download not delivered to ~/Downloads')
    assert any(x['path']=='/download' and 'Firefox/' in x['agent'] for x in traffic)
    checkpoint('firefox-download')
def edit():
    press('meta_l','e');in_win('thunar',40)
    location('/home/neinos/Downloads/harbor-notes.txt')
    in_win('mousepad',45)
    checkpoint('download-open')
    press('ctrl','end');type_text(extra);press('ret');press('ctrl','s')
    wait(lambda:shown_value('Downloads/harbor-notes.txt',digest(edited)),45,'Saved Mousepad bytes differ from expected content')
    checkpoint('editor-save')
    press('alt','f4')
def file_ops():
    press('meta_l','e');in_win('thunar',45)
    location('/home/neinos/Downloads');time.sleep(2)
    assert latest()['downloads']==['harbor-notes.txt'],'Unexpected Download directory content; did not select files'
    press('ctrl','a');press('f2');time.sleep(1);press('ctrl','a');type_text('dispatch-review.txt');press('ret')
    wait(lambda:shown_value('Downloads/dispatch-review.txt',digest(edited)),30,'Thunar rename did not retain changed bytes')
    checkpoint('files-rename')
    press('ctrl','a');press('ctrl','x');location('/home/neinos/Documents');time.sleep(2);press('ctrl','v')
    wait(lambda:shown_value('Documents/dispatch-review.txt',digest(edited)) and 'Downloads/dispatch-review.txt' not in latest()['files'],30,'Thunar did not move the edited file')
    checkpoint('files-move')
    location('/home/neinos/Documents/dispatch-review.txt');in_win('mousepad',40)
    wait(lambda:find_line('Dock lamps verified'),45,'Reopened edited content not visible')
    checkpoint('files-reopen')
def terminal():
    press('meta_l','ret');in_win('foot',50)
    type_text('echo SEAGLASS47');press('ret')
    wait(lambda:find_line('SEAGLASS47'),35,'Shell output not visible')
    checkpoint('terminal')
    press('alt','tab')
    wait(lambda:latest().get('active') and 'foot' not in latest()['active'].casefold(),25,'Alt+Tab did not change focus')
    checkpoint('window-switch')
def audio():
    press('meta_l','ret');in_win('foot',40)
    if not latest().get('devices','').strip() or not latest()['volume'] or 'dummy' in latest()['default_sink'].casefold() or 'auto_null' in latest()['default_sink']:
        raise RuntimeError('No identified non-dummy PipeWire output')
    type_text('wpctl set-volume @DEFAULT_AUDIO_SINK@ 37%');press('ret')
    wait(lambda:latest().get('volume','').startswith('Volume: 0.37'),25,'Native mixer did not acknowledge 37 percent')
    type_text('wpctl get-volume @DEFAULT_AUDIO_SINK@');press('ret')
    checkpoint('audio-mixer')
    type_text('pavucontrol');press('ret');in_win('pavucontrol',60)
    checkpoint('audio-control')
def lock():
    if latest()['account']=='P':
        raise RuntimeError('Fresh image already configured; no known disposable credential')
    press('ctrl','alt','f2')
    wait(lambda:find_line('Enter SETUP|choose a password'),48,'Shipped enrollment console not visible')
    frame('account-setup')
    type_text('SETUP');press('ret')
    wait(lambda:find_line('^New password'),35,'PAM new-password prompt not visible')
    password=''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(24))
    type_text(password);press('ret')
    wait(lambda:find_line('Retype new password|Repeat.*password'),35,'PAM repeat prompt not visible')
    type_text(password);press('ret')
    wait(lambda:latest()['account']=='P',30,'Guest account did not change to password-configured')
    press('ctrl','alt','f1');time.sleep(6)
    press('meta_l','l');wait(lambda:latest().get('lock_running'),35,'swaylock did not start')
    checkpoint('screen-locked')
    type_text(password);press('ret')
    wait(lambda:not latest().get('lock_running') and latest().get('active'),40,'PAM unlock did not return to desktop')
    checkpoint('screen-unlocked')

child=run/'child.qcow2'
sp.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',str(base),str(child)],check=True)
audio_available='virtio-sound-pci' in sp.run(['qemu-system-aarch64','-device','help'],capture_output=True,text=True).stdout
env={**os.environ,'NEINOS_QA_READ_ONLY_CDROM':str(run/'test.iso'),'NEINOS_QA_NETWORK':'1',
    'NEINOS_QA_AUDIO':'1' if audio_available else '0','NEINOS_QEMU_ARM64':str(HERE/'qemu-fixture')}
launcher=HERE.parents[2]/'foundation/run-delta-arm64-vm.sh'
log=(out/'qemu.log').open('w')
proc=sp.Popen([str(launcher),str(child),str(boot)],env=env,stdout=log,stderr=sp.STDOUT)
try:
    wait(lambda:(boot/'qmp.sock').exists(),50,'Missing monitor')
    q=QMP(boot/'qmp.sock')
    report['emulator_args']=Path(f'/proc/{proc.pid}/cmdline').read_bytes().decode().rstrip('\0').split('\0')
    assert '-kernel' not in report['emulator_args'] and any('restrict=on,guestfwd=' in k for k in report['emulator_args'])
    report['resources']={'memory':q.call('query-memory-size-summary'),'cpus':q.call('query-cpus-fast'),'audio_emulated':audio_available}
    wait(lambda:(boot/'serial.log').is_file() and b' login:' in (boot/'serial.log').read_bytes(),370,'Guest failed to reach normal login')
    startpoint=wait(lambda:find_line('Open desktop'),320,'Setup window not visible')
    frame('setup');click(startpoint);note('Completed first graphical setup')
    for _ in range(2):
        press('meta_l','ret');time.sleep(7)
        type_text('udisksctl mount -b /dev/sr0; python3 /media/neinos/KERNTEST/probe.py &');press('ret')
        try:
            wait(lambda:len(observations)>0,35,'Observer did not reach isolated fixture')
            break
        except TimeoutError:
            frame('probe-launch-attempt')
    else: raise RuntimeError('Read-only observer failed to attach through ordinary terminal')
    assert latest()['efi'] and latest()['uid']==1000 and latest()['arch']=='aarch64' and len(latest()['interfaces'])>=2
    report['guest']=latest();note('Reached installed desktop with isolated fixture')
    for name,fn in [('firefox-browse',browse),('firefox-download',download),('editor-save',edit),('files-move-reopen',file_ops),('window-switch',terminal),('audio-control',audio),('account-lock',lock)]:
        task(name,fn)
    report['passed']=all(report['stages'][name]['passed'] for name in ('firefox-browse','firefox-download','editor-save','files-move-reopen','window-switch','audio-control','account-lock'))
except Exception as exc:
    report['error']=str(exc);report['passed']=False
    if 'q' in globals(): frame('failure')
finally:
    server.shutdown()
    if proc.poll() is None: proc.terminate();proc.wait(timeout=20)
    report['sealed_after']=image_hash()
    report['fixture_requests']=traffic
    report['pct_observations']=len(observations)
    save()
    assert report['sealed_after']==sha
    if not report.get('passed'): sys.exit(1)
