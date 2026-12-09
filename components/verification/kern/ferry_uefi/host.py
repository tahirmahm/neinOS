"""Isolated ordinary UEFI boot. Read only from frozen snapshots at each observation."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
import time
from PIL import Image
from qmp import QMP
from screen import Display

here = Path(__file__).resolve().parent
run = Path(os.environ["FERRY_RUN"]).resolve()
evidence = run/"evidence"
disk = run/"neinos-0.4-kern-complete-arm64-ec2.qcow2"
sha = "aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59"
with disk.open("rb") as f:
    assert disk.stat().st_size == 2239758336 and hashlib.file_digest(f,"sha256").hexdigest() == sha
child, machine = run/"child.qcow2", run/"vm"
sp.run(["qemu-img","create","-f","qcow2","-F","qcow2","-b",str(disk),str(child)],check=True)
launcher = here.parents[2]/"foundation"/"run-delta-arm64-vm.sh"
env = {**os.environ,"NEINOS_QA_READ_ONLY_CDROM":str(run/"qa.iso"),"NEINOS_QA_NEON":"1"}
serial = machine/"serial.log"
started = time.monotonic()

def wait_until(fn, timeout):
    deadline = time.monotonic()+timeout
    while time.monotonic()<deadline:
        if fn():
            return
        if process.poll() is not None:
            raise RuntimeError("guest process exited")
        time.sleep(2)
    raise TimeoutError("guest startup exceeded its budget")

def frame(label):
    output = run/"screen.ppm"
    q.call("screendump",{"filename":str(output)})
    with Image.open(output) as im:
        im.save(evidence/(label+".png"))
    output.unlink()

def extract(frozen, *names):
    args = [sys.executable,str(here/"read-ext4.py"),str(frozen),str(evidence)]
    args.extend("/home/neinos/ferry-qa/"+name for name in names)
    return sp.run(args,capture_output=True,timeout=45).returncode == 0

def snapshot(index):
    frozen = q.snapshot(run/f"snap-{index}.qcow2")
    return frozen

with (evidence/"qemu.log").open("w") as log:
    process = sp.Popen([str(launcher),str(child),str(machine)],env=env,stdout=log,stderr=sp.STDOUT)
try:
    wait_until(lambda: (machine/"qmp.sock").exists(),90)
    q = QMP(machine/"qmp.sock")
    wait_until(lambda: serial.exists() and b" login:" in serial.read_bytes(),300)
    profile = {"sealed_sha256":sha,"bytes":disk.stat().st_size,"runner_arch":platform.machine(),
               "host_kernel":platform.release(),"login_wall_seconds":round(time.monotonic()-started,3),
               "command":Path(f"/proc/{process.pid}/cmdline").read_bytes().decode().strip("\0").split("\0"),
               "query_cpus":q.call("query-cpus-fast"),"query_memory_size":q.call("query-memory-size-summary")}
    (evidence/"host.json").write_text(json.dumps(profile,indent=2)+"\n")
    display = Display(machine,run,evidence,process)
    target = display.wait("setup",lambda: display.phrase("open","desktop") if "welcome" in display.text.lower() else None,620)
    display.click(target)
    display.wait("desktop",lambda: not display.phrase("open","desktop") and "intelligence" in display.text.lower(),145)
    # Standard shell accelerator as on the primary guest. The CD holds QA only.
    command = "udisksctl mount -b /dev/sr0 > ferry-mount.log 2>&1; python3 \"$(lsblk -no MOUNTPOINT /dev/sr0)/run.py\" > ferry-launch.log 2>&1"
    for attempt in range(2):
        q.key("meta_l","ret")
        display.wait("terminal-"+str(attempt),lambda: "neinos-delta" in display.text.lower() or "neinos@" in display.text.lower(),145)
        q.text(command)
        q.key("ret")
        time.sleep(35)
        frozen = snapshot("launch-"+str(attempt))
        if extract(frozen,"start"):
            print("Read-only CD observer launched in the desktop session",flush=True)
            break
        frame("startup-"+str(attempt))
        for filename in ("ferry-mount.log","ferry-launch.log"):
            sp.run([sys.executable,str(here/"read-ext4.py"),frozen,str(evidence),"/home/neinos/"+filename],capture_output=True,timeout=25)
    else:
        raise RuntimeError("Terminal did not start the CD observer")
    for pos in range(26):
        time.sleep(60)
        frozen = snapshot(pos)
        if extract(frozen,"progress.json"):
            row = json.loads((evidence/"progress.json").read_text())
            print("Guest samples",len(row.get("samples",[])),"latest",row.get("samples",[{}])[-1:],flush=True)
        if pos in (0,5):
            frame("monitor-"+str(pos))
        if extract(frozen,"done"):
            assert extract(frozen,"result.json")
            break
    else:
        raise TimeoutError("No terminal outcome after the full production synthesis allowance")
    frame("final")
    for name in ("request.png","pending.png","draft.png","edit-1.png","edit-2.png","failed.png","objective.db","compiler.log"):
        extract(frozen,name)
    logfile = evidence/"compiler.log"
    if logfile.exists():
        # Retain exclusively the compiler's structured counters. No prompt echo or Qt chatter.
        rows = [json.loads(line[len("KERN adaptive "):]) for line in logfile.read_text(errors="replace").splitlines()
                if line.startswith("KERN adaptive ")]
        (evidence/"compiler-counters.json").write_text(json.dumps(rows,indent=2)+"\n")
        logfile.unlink()
    row = json.loads((evidence/"result.json").read_text())
    print("Native outcome",row.get("passed"),row.get("error"),row.get("generation_wall_seconds"),flush=True)
    if not row.get("passed"):
        raise RuntimeError("Read result.json for the native outcome")
finally:
    if serial.exists():
        shutil.copyfile(serial,evidence/"serial.log")
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(15)
    except sp.TimeoutExpired:
        process.kill()
        process.wait()
