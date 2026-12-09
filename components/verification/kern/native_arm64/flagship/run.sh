#!/bin/bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$1 uid=$2 gid=$3 name=$4
root=$work/root
out=$work/evidence/$name
traces=$work/flagship-processes
mkdir "$traces"
# Each invocation starts a fresh ordinary-user process. Only QA controls and
# evidence reside in /tmp and /mnt; the installed root remains read-only.
phase() {
    local phase=$1 code=0
    strace -ff -qq -e trace=execve -s 256 -o "$traces/$phase" \
      env -i PATH=/usr/bin:/bin HOME=/home/neinos USER=neinos LANG=C.UTF-8 XDG_RUNTIME_DIR=/tmp/runtime \
        QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QUICK_CONTROLS_STYLE=Basic \
        /usr/sbin/chroot --userspec="$uid:$gid" --groups="$gid" "$root" \
        /usr/bin/setpriv --no-new-privs /usr/bin/python3 -I -B /tmp/workflow.py "$phase" \
        > "$work/$phase.private-log" 2>&1 || code=$?
    python3 "$here/../telemetry.py" "$work/$phase.private-log" "$out/$phase-runtime.json"
    python3 "$here/processes.py" "$traces" "$phase" "$out"
    if [[ ! -s "$out/$phase.json" ]]; then
        python3 - "$work/$phase.private-log" "$out/$phase-startup.txt" <<'PY'
from pathlib import Path
import sys
lines=Path(sys.argv[1]).read_text(errors="replace").splitlines()
errors=[l[:240] for l in lines if l.startswith(("Traceback","ImportError","ModuleNotFoundError","RuntimeError","PermissionError","OSError","KeyError","sqlite3.","strace:","FileNotFoundError","ValueError","AssertionError","TypeError"))]
Path(sys.argv[2]).write_text("\n".join(errors[-10:])+"\n")
PY
    fi
    printf '%s exit=%s\n' "$phase" "$code"
    return "$code"
}
if ! phase source; then phase source-retry || true; fi
if [[ -f $out/source-id.json ]]; then
    if ! phase extension; then phase extension-retry || true; fi
fi
if ! phase recipient; then phase recipient-retry || true; fi
phase disable || true
if [[ -f $out/extended-id.json && -f $out/recipient-id.json ]]; then
    phase compose || true
    phase audit || true
    if [[ -f $out/audit-id.json ]]; then
        phase grant-one || true
        phase grant-two || true
        if jq -e .passed "$out/grant-one.json" >/dev/null && jq -e .passed "$out/grant-two.json" >/dev/null; then
            phase activate-before || true
            phase mutate || true
            phase activate-after || true
            phase prime-race || true
            phase race || true
        fi
    fi
    if [[ -f $out/compose-id.json ]]; then phase replay || true; fi
fi
phase unavailable || true
python3 "$here/summary.py" "$out"
