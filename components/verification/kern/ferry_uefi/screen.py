"""Locate and click actual guest desktop controls through the QMP scanout."""
import csv
import io
import json
import re
import shutil
import socket
import subprocess
import time

def normalized(text):
    return re.sub(r'[^a-z0-9]','',text.casefold())


class Display:
    def __init__(self, boot, work, out, guest):
        self.work,self.out,self.guest = work,out,guest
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
        self.call('screendump',{'filename':str(self.work/'frame.ppm')})
        with Image.open(self.work/'frame.ppm') as frame:
            self.width,self.height=frame.size
            frame.save(self.out/'latest.png')
        proc=subprocess.run(['tesseract',str(self.out/'latest.png'),'stdout','--psm','11','tsv'],capture_output=True,check=True,text=True)
        lines={}
        for word in csv.DictReader(io.StringIO(proc.stdout),delimiter='\t',quoting=csv.QUOTE_NONE):
            text=word.get('text') or ''
            if not normalized(text): continue
            key=tuple(word[k] for k in ('block_num','par_num','line_num'))
            lines.setdefault(key,[]).append((normalized(text),int(word['left']),int(word['top']),int(word['width']),int(word['height']),text))
        self.lines=list(lines.values())
        self.text='\n'.join(' '.join(word[5] for word in line) for line in self.lines)
        (self.out/'latest.txt').write_text(self.text+'\n')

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
            if self.guest.poll() is not None: raise RuntimeError('QEMU stopped before '+name)
            self.sample()
            value=predicate()
            if value:
                shutil.copyfile(self.out/'latest.png',self.out/(name+'.png'))
                shutil.copyfile(self.out/'latest.txt',self.out/(name+'.txt'))
                print('Observed '+name,flush=True)
                return value
            time.sleep(6)
        raise TimeoutError('No verified graphical '+name+' before deadline')

    def click(self,point):
        x,y=point
        self.call('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':round(x*32767/(self.width-1))}},{'type':'abs','data':{'axis':'y','value':round(y*32767/(self.height-1))}}]})
        for down in (True,False):
            self.call('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]})
            time.sleep(.15)


