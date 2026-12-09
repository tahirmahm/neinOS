"""Bundle only changed native desktop files from EC2 and Phase A staging roots."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("baseline", type=Path)
parser.add_argument("stage", type=Path)
parser.add_argument("archive", type=Path)
args = parser.parse_args()
entries = []
for new in sorted(args.stage.rglob("*")):
    if new.is_symlink() or not new.is_file():
        continue
    path = new.relative_to(args.stage)
    old = args.baseline / path
    if old.is_symlink():
        raise ValueError(f"Destination is a symlink: {path}")
    before = old.read_bytes() if old.exists() else None
    data = new.read_bytes()
    if data == before:
        continue
    entries.append(dict(path=str(path), base=hashlib.sha256(before).hexdigest() if before is not None else None,
                        new=base64.b64encode(data).decode(), mode=new.stat().st_mode & 0o777))
if not entries:
    raise SystemExit("No changed files were staged.")
with tarfile.open(args.archive, "x:gz") as archive:
    for name, content in [("payload.json", json.dumps(entries, separators=(",", ":")).encode()),
                          ("update.py", Path(__file__).with_name("update.py").read_bytes()),
                          ("phase-a.sh", Path(__file__).with_name("phase-a.sh").read_bytes()),
                          ("session-report.py", Path(__file__).with_name("session-report.py").read_bytes()),
                          ("renderer.py", Path(__file__).with_name("renderer.py").read_bytes())]:
        item = tarfile.TarInfo("kern-phase-a/" + name)
        item.size = len(content)
        item.mode = 0o644
        archive.addfile(item, io.BytesIO(content))
print(f"{len(entries)} updated files, {args.archive.stat().st_size} bytes")
