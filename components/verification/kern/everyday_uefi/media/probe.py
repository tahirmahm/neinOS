"""Read-only guest observations sent exclusively to the isolated verification fixture."""
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import time
import urllib.request

HOME=Path.home()
URL='http://10.0.2.100:8080/probe'
def command(*args):
    try:
        p=subprocess.run(args,capture_output=True,text=True,timeout=4)
        return p.stdout.strip()[:2800]
    except (OSError,subprocess.TimeoutExpired):
        return ''
def profile():
    return dict(uid=os.getuid(),arch=platform.machine(),kernel=platform.release(),efi=Path('/sys/firmware/efi').is_dir(),
                cpu=os.cpu_count(),interfaces=[name for _,name in socket.if_nameindex()],boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                audio=command('pactl','list','short','sinks'),default_sink=command('pactl','get-default-sink'),
                devices=Path('/proc/asound/cards').read_text() if Path('/proc/asound/cards').exists() else '',
                memory=Path('/proc/meminfo').read_text().splitlines()[0])
meta=profile()
for sequence in range(1100):
    files={}
    for folder in ('Downloads','Documents',''):
        for name in ('harbor-notes.txt','dispatch-review.txt'):
            rel=Path(folder)/name
            path=HOME/rel
            if path.is_file() and not path.is_symlink() and path.stat().st_size<=4096:
                content=path.read_bytes()
                files[str(rel)]={'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest(),
                                 'content':content.decode(errors='replace')}
    account=command('passwd','-S').split()
    data={**meta,'seq':sequence,'files':files,'downloads':sorted(p.name for p in (HOME/'Downloads').glob('*'))[:20],
          'windows':command('wlrctl','toplevel','list'),'active':command('wlrctl','toplevel','list','state:active'),
          'volume':command('wpctl','get-volume','@DEFAULT_AUDIO_SINK@'),'account':account[1] if len(account)>1 else '',
          'lock_running':bool(command('pgrep','-x','swaylock'))}
    try:
        with urllib.request.urlopen(urllib.request.Request(URL,data=json.dumps(data).encode(),method='POST'),timeout=3) as response:
            response.read(10)
    except OSError:
        pass
    time.sleep(2)
