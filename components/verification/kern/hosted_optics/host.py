"""Run a normal EFI boot with a separate full VirtIO 3D GPU and a read-only test CD."""
from pathlib import Path
import hashlib,json,os,re,subprocess as sp,sys,time
from qmp import QMP
here=Path(__file__).resolve().parent
r=Path(os.environ['OPTICAL_RUN']); ev=r/'evidence';ev.mkdir(exist_ok=True)
image=r/'neinos-0.4-kern-complete-arm64-ec2.qcow2'
sha='aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59'
with image.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==sha
serial=ev/'efi-serial.log';qmp=r/'qmp.sock';child=r/'child.qcow2'
sp.run(['qemu-img','create','-f','qcow2','-F','qcow2','-b',str(image),str(child)],check=True)
fw=next(p for p in (Path('/usr/share/qemu-efi-aarch64/QEMU_EFI.fd'),Path('/usr/share/AAVMF/AAVMF_CODE.fd')) if p.exists())
args=['qemu-system-aarch64','-machine','virt,gic-version=3','-accel','tcg,tb-size=512','-cpu','max,sve=off,sme=off','-smp','4','-m','4096','-bios',str(fw),'-nodefaults','-no-reboot','-device','virtio-gpu-gl-pci','-display','gtk,gl=on','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet','-drive',f'if=none,id=system,format=qcow2,file={child}','-device','virtio-blk-pci,drive=system,bootindex=0','-nic','none','-qmp',f'unix:{qmp},server=on,wait=off','-serial',f'file:{serial}','-device','virtio-scsi-pci,id=qa_scsi','-drive',f'if=none,id=qa_cd,media=cdrom,format=raw,readonly=on,file={r}/qa.iso','-device','scsi-cd,bus=qa_scsi.0,drive=qa_cd']
(ev/'host.json').write_text(json.dumps({'sealed_sha256':sha,'bytes':image.stat().st_size,'qemu':args},indent=2))
def capture(n):
 sp.run(['import','-display',os.environ['DISPLAY'],'-window','root','-resize','800x500',str(ev/(n+'.jpg'))],timeout=20,check=False)
def log(s):print(s,flush=True)
def extract(old,name):
 return sp.run([sys.executable,str(here/'read-ext4.py'),old,str(ev),'/home/neinos/kern-optics/'+name],capture_output=True,timeout=22).returncode==0
def found():
 # The actual active terminal or setup window can be checked in the full hosted frame.
 return serial.exists() and b' login:' in serial.read_bytes()
with (ev/'qemu.log').open('w') as fout:
 process=sp.Popen(args,stdout=fout,stderr=sp.STDOUT)
try:
 for _ in range(90):
  if qmp.exists():break
  if process.poll() is not None:raise RuntimeError('QEMU startup failed; inspect qemu.log')
  time.sleep(1)
 q=QMP(qmp)
 for _ in range(120):
  if found():break
  if process.poll() is not None:raise RuntimeError('QEMU exited during boot')
  time.sleep(2)
 if not found():raise RuntimeError('Normal EFI boot did not reach serial login')
 # Cold systemd and the first-run UI may map after the serial login screen.
 time.sleep(55)
 capture('host-desktop')
 command='udisksctl mount -b /dev/sr0; python3 /media/neinos/KERNTEST/run.py'
 for attempt in range(2):
  q.key('meta_l','ret');time.sleep(10)
  q.text(command);q.key('ret');time.sleep(30)
  old=q.snapshot(r/f'active-start-{attempt}.qcow2')
  if extract(old,'suite.log'):
   log('Guest suite started');break
  capture('startup-attempt-'+str(attempt))
  if attempt==1:raise RuntimeError('Guest graphical terminal did not start the observer; inspect host frames and serial log')
 old=None
 for i in range(36):
  time.sleep(28)
  old=q.snapshot(r/f'active-results-{i}.qcow2')
  if extract(old,'suite.log'):
   log((ev/'suite.log').read_text()[-330:])
  if extract(old,'done'):break
 else: raise RuntimeError('Guest suite exceeded the observation budget')
 names=['results.json','repeat.json','preview-final.json','scale.json','suite.log','searchlight-view.json','native-searchlight.png','native-desktop.png','scale-preview.png','files-preview-final.png']
 for name in names:extract(old,name)
 for name in ['results.json','repeat.json']:
  if not (ev/name).is_file():continue
  for stem,item in json.loads((ev/name).read_bytes()).get('captures',{}).items():
   assert extract(old,stem+'.png')
   assert hashlib.sha256((ev/(stem+'.png')).read_bytes()).hexdigest()==item['sha256']
 capture('host-final')
 d=json.loads((ev/'results.json').read_bytes())
 if d.get('failure') or not d.get('finished') or d.get('baseline',{}).get('live',{}).get('active')!='Frost':raise RuntimeError('Packaged optical calibration did not complete; inspect results.json')
finally:
 if process.poll() is None:process.terminate()
 try:process.wait(timeout=15)
 except sp.TimeoutExpired:process.kill();process.wait()
