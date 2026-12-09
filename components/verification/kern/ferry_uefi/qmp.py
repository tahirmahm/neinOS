import json,socket,sys,time
from pathlib import Path
class QMP:
 def __init__(self,path):
  self.sock=socket.socket(socket.AF_UNIX);self.sock.settimeout(8);self.sock.connect(str(path));self.f=self.sock.makefile('rb')
  assert 'QMP' in json.loads(self.f.readline()); self.call('qmp_capabilities')
 def call(self,name,args=None):
  self.sock.sendall((json.dumps({'execute':name,'arguments':args or {}})+'\n').encode())
  while True:
   ans=json.loads(self.f.readline())
   if 'return' in ans:return ans['return']
   if 'error' in ans:raise RuntimeError(ans['error'])
 def key(self,*keys):
  self.call('input-send-event',{'events':[{'type':'key','data':{'down':down,'key':{'type':'qcode','data':k}}} for down in (True,False) for k in (keys if down else reversed(keys))]})
 def text(self,text):
  special={">":("shift","dot"),"&":("shift","7"),'"':("shift","apostrophe"),"$":("shift","4"),"(":("shift","9"),")":("shift","0"),"@":("shift","2"),' ':'spc','/':'slash' ,';':'semicolon','.':'dot','-':'minus'}
  for c in text:
   keys = special.get(c,("shift",c.lower()) if c.isupper() else (c,))
   self.key(*((keys,) if isinstance(keys,str) else keys));time.sleep(.09)
 def snapshot(self,path):
  self.call('stop')
  try:
   old=next(r['inserted']['file'] for r in self.call('query-block') if r['device']=='system')
   self.call('blockdev-snapshot-sync',{'device':'system','snapshot-file':str(path),'format':'qcow2'})
  finally:self.call('cont')
  return old
