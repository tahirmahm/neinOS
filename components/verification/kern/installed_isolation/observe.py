"""Read a single known, parked, unprivileged SIS worker using ordinary host procfs."""
import json
import os
from pathlib import Path
import platform
import re
import sys
import time

control = Path(sys.argv[1]); launched = int(sys.argv[2]); uid = int(sys.argv[3]); gid = int(sys.argv[4]); out = Path(sys.argv[5])

def status(pid):
    fields = ('Name', 'State', 'Pid', 'PPid', 'Uid', 'Gid', 'Threads', 'CapInh', 'CapPrm', 'CapEff', 'CapBnd', 'CapAmb', 'NoNewPrivs', 'Seccomp', 'Seccomp_filters')
    data = dict(line.split(':', 1) for line in (Path('/proc')/str(pid)/'status').read_text().splitlines())
    return {k:d.strip() for k,d in data.items() if k in fields}

start = time.monotonic()
while not (control/'pid.json').exists():
    if time.monotonic()-start>10 or not Path(f'/proc/{launched}').exists():
        raise RuntimeError('Test client did not report a worker within ten seconds')
    time.sleep(0.005)
ids = json.loads((control/'pid.json').read_text()); parent = ids['client']; pid = ids['worker']
parents = {parent}; check = parent
while check != launched and check>1:
    check = int(status(check)['PPid']); parents.add(check)
assert launched in parents and int(status(pid)['PPid']) == parent
pre = status(parent); end = time.monotonic()+5
while True:
    state = status(pid)
    if state['NoNewPrivs']=='1' and state['Seccomp']=='2' and int(state['Seccomp_filters'])>int(pre['Seccomp_filters']): break
    if time.monotonic()>end: raise RuntimeError('Normal worker did not install its additional syscall filter')
    time.sleep(0.005)
root = Path('/proc')/str(pid)
assert all(int(x)==uid for x in state['Uid'].split()) and all(int(x)==gid for x in state['Gid'].split())
assert all(int(state[k], 16)==0 for k in ('CapInh','CapPrm','CapEff','CapAmb'))
assert os.getsid(pid)==pid and os.path.samefile(root/'cwd',root/'root')
argv = (root/'cmdline').read_bytes().decode().rstrip('\0').split('\0'); assert argv==['/usr/bin/python3','-I','-B','-S','/usr/share/neinos-kern/_kern_worker.py']
assert len((root/'environ').read_bytes())==0
fds={f.name: os.readlink(f) for f in (root/'fd').iterdir()};assert set(fds)=={'0','1','2'}
assert fds['0'].startswith('pipe:[') and fds['1'].startswith('pipe:[') and fds['0']!=fds['1'] and fds['2'].endswith('/dev/null')
expected={'Max cpu time':3,'Max address space':128*1024*1024,'Max stack size':8*1024*1024,'Max core file size':0,'Max file size':0,'Max processes':0,'Max open files':3}
limits={}
for line in (root/'limits').read_text().splitlines():
    match=re.fullmatch(r'(.+?)\s{2,}(\d+|unlimited)\s+(\d+|unlimited)\s*(\w+)?\s*',line)
    if match and match[1] in expected:
        soft,hard=map(int,match.group(2,3));assert soft==hard and hard<=expected[match[1]]
        limits[match[1]]={'soft':soft,'hard':hard,'units':match[4] or ''}
assert set(limits)==set(expected)
record={'runner_kernel':platform.release(),'architecture':platform.machine(),'scope':'Read-only EC2 guest filesystem on a native ARM64 runner kernel. The parent and worker ran as the installed neinos user in an offline namespace. A trusted root test observer alone read procfs. No debugger or tracing was attached.',
        'parent':pre,'worker':state,'argv':argv,'cwd_equals_process_root':True,'environment_bytes':0,'session_id':os.getsid(pid),'fds':fds,'limits':limits,'wait_channel':(root/'wchan').read_text().strip()}
out.write_text(json.dumps(record,indent=2)+'\n');(control/'observed').touch(mode=0o644)
