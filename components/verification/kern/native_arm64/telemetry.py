"""Export only known numerical adaptive counters; never attach raw provider output."""
import json
from pathlib import Path
import sys

events, outcomes, diagnostics = [], [], set()
for line in Path(sys.argv[1]).open(errors="replace"):
    for indicator in ("ModuleNotFoundError", "ImportError", "Qt platform plugin", "error while loading shared libraries",
                      "chroot: failed to run", "Permission denied", "Illegal instruction", "Out of memory"):
        if indicator in line:
            diagnostics.add(indicator)
    if not line.startswith("KERN adaptive ") or len(line) > 4096:
        continue
    body = line.removeprefix("KERN adaptive ").strip()
    outcome = body.startswith("outcome ")
    try:
        row = json.loads(body.removeprefix("outcome "))
    except ValueError:
        continue
    if not isinstance(row, dict):
        continue
    if outcome and len(outcomes) < 2:
        keep = ("verify_seconds", "start_seconds", "peak_model_rss_kib", "attempts", "threads", "child_reaped")
        outcomes.append({key: row[key] for key in keep if type(row.get(key)) in (bool, int, float)})
    elif len(events) < 128 and row.get("phase") in ("submitted", "prefill", "generating", "stream-ended", "stream-interrupted"):
        keep = ("seconds", "prompt_processed", "predicted_tokens", "content_chunks")
        events.append({"phase": row["phase"], **{key: row[key] for key in keep if type(row.get(key)) in (int, float)}})
Path(sys.argv[2]).write_text(json.dumps({"events": events, "outcomes": outcomes, "startup_indicators": sorted(diagnostics)}, indent=2, allow_nan=False) + "\n")
