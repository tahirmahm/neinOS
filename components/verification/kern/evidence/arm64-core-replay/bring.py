"""One-time QA import of a recorded SIS document through the installed Objective Store."""
from pathlib import Path
import hashlib,json,os,sys
sys.path.insert(0,"/usr/share/neinos-kern")
from store import Store
from models import ModelManager
s=Store()
artifact=Path(__file__).with_name("printing.json")
src=json.loads(artifact.read_bytes()); assert src["architecture"]=="x86_64"
assert not s.list(), "Use a fresh user store"
r=s.create(src["case"]["prompt"],src["program"])
assert r["values"]=={"in_sheets":15,"in_copies":31,"in_spoilage":22}
assert r["results"]["out_usable_impressions"]==443
w={"boot_id":Path("/proc/sys/kernel/random/boot_id").read_text().strip(),"architecture":os.uname().machine,"uid":os.getuid(),"source_sha256":hashlib.sha256(artifact.read_bytes()).hexdigest(),"record":r}
Path.home().joinpath("core-replay-first.json").write_text(json.dumps(w,indent=2)+"\n")
print("Imported",r["id"],r["results"])
