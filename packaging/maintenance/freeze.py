"""Write the reviewed candidate lock; committing it requests a build on the distribution branch."""
import argparse
import json
from pathlib import Path
import re
import sys

path = Path(__file__).with_name("build-request.json")
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--source", help="full frozen product commit, already pushed to this repository")
p.add_argument("--settings-evidence", help="path or permalink for the passing repair qualification")
args = p.parse_args()
if args.source or args.settings_evidence:
    value = {"source":args.source,"settings_evidence":args.settings_evidence}
else:
    value = json.loads(path.read_text())
if (set(value) != {"source","settings_evidence"} or not isinstance(value["source"],str)
        or not re.fullmatch(r"[a-f0-9]{40}",value["source"])
        or not isinstance(value["settings_evidence"],str) or not 1<=len(value["settings_evidence"])<=512
        or not value["settings_evidence"].isprintable()):
    sys.exit("Supply the exact product commit and the passing Settings evidence reference.")
if args.source:
    path.write_text(json.dumps(value,indent=2)+"\n")
print(value["source"])
