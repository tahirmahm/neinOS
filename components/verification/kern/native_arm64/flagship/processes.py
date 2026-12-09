"""Count successful executable images from per-PID traces. Never export full argv."""
import collections
import json
from pathlib import Path
import re
import sys

directory, phase, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
processes = []
for path in sorted(directory.glob(phase + ".*")):
    pid = path.suffix[1:]
    if not pid.isdigit():
        continue
    for line in path.read_text(errors="replace").splitlines():
        match = re.match(r'execve\("([^"]+)", .*\)\s+= 0$', line)
        if not match:
            continue
        base = Path(match[1]).name
        label = base
        if base.startswith("python3"):
            for name in ("_kern_worker.py", "model_runner.py", "maintenance.py", "workflow.py"):
                if re.search(r'"[^"]*/'+re.escape(name)+r'"',line):
                    label = name
                    break
        processes.append({"pid": int(pid), "executable": label})
counts = collections.Counter(p["executable"] for p in processes)
(out / (phase+"-exec.json")).write_text(json.dumps({"phase":phase,"counts":dict(counts),"execs":processes},indent=2)+"\n")
