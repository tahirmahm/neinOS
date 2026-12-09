#!/bin/sh
set -eu
# Inputs are a checkout of the frozen commit and the pinned Linux x64 model cache.
: "${KERN_SOURCE:?set KERN_SOURCE to the frozen checkout}"
: "${MODEL_CACHE:?set MODEL_CACHE to the approved weights and extracted b13077 runtime}"
: "${PAIR_OUT:?set PAIR_OUT to a new result directory}"
: "${CPU_ID:?set CPU_ID to an allowed logical CPU}"
case "$PAIR_OUT" in /*) ;; *) echo "PAIR_OUT must be an absolute path" >&2; exit 2 ;; esac
src=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
git -C "$KERN_SOURCE" cat-file -e cfef7602c8c568f306c4a0007372c87666de326c:components/kern
mkdir "$PAIR_OUT"
runtime="$PAIR_OUT/runtime"
mkdir "$runtime"
git -C "$KERN_SOURCE" archive cfef760:components/kern | tar -xf - -C "$runtime"
printf '%s\n' '{"synthesis_profile":"compact"}' > "$runtime/release.json"
cp "$src/oracle.json" "$src/oracle-extra.json" "$PAIR_OUT/"
export MODEL_CACHE PAIR_OUT
export PYTHONPATH="$runtime" PYTHONDONTWRITEBYTECODE=1
nice -n 19 taskset -c "$CPU_ID" bwrap --unshare-net --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp \
    --bind "$PAIR_OUT" "$PAIR_OUT" -- /usr/bin/python3 "$src/paired_runner.py" 2>"$PAIR_OUT/progress.log"
/usr/bin/python3 "$src/score.py" "$PAIR_OUT"
/usr/bin/python3 "$src/aggregate.py" "$PAIR_OUT"
