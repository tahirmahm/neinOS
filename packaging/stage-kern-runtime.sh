#!/usr/bin/env bash
# Stage a native KERN overlay over the verified installed Sprint III disk.
set -euo pipefail

usage() {
    echo 'Usage: stage-kern-runtime.sh core NEW_STAGE | complete NEW_STAGE MODEL_ID VERIFIED_GGUF' >&2
    exit 2
}
[[ $# -ge 2 ]] || usage
edition=$1
profile=${NEINOS_KERN_SYNTHESIS_PROFILE:-adaptive}
case "$profile" in standard|compact|adaptive|tcg-evaluation|tcg-standard-evaluation) ;; *) echo 'Unknown synthesis profile.' >&2; exit 2 ;; esac
case "$edition:$#" in core:2|complete:4) ;; *) usage ;; esac
repo=$(cd -- "$(dirname -- "$0")/.." && pwd)
source_dir="$repo/components/kern"
dest=$(realpath -m -- "$2")
[[ ! -e "$dest" && ! -L "$dest" ]] || { echo 'Choose a new stage directory.' >&2; exit 1; }
scratch=$(mktemp -d --tmpdir="$(dirname -- "$dest")" .kern-stage.XXXXXXXX)
trap 'rm -rf -- "$scratch"' EXIT
stage="$scratch/root"
install -d "$stage"
DESTDIR="$stage" PREFIX=/usr "$repo/components/liquid/install.sh"
install -Dm644 "$repo/LICENSE" "$stage/usr/share/doc/neinos-kern/LICENSE"
kern="$stage/usr/share/neinos-kern"
install -Dm644 "$repo/components/liquid/design/TrafficLights.qml" "$kern/ui/TrafficLights.qml"
for filename in engine.py store.py vektor.py sandbox.py _kern_worker.py synthesis.py models.py model_runner.py remote_provider.py formula.py tcg_profile.py maintenance.py observation_closure.py literal_flight.py registry.py composition.py; do
    test -s "$source_dir/$filename"
done
test -s "$source_dir/ui/launch.py"
while IFS= read -r -d '' asset; do
    install -Dm644 "$asset" "$kern/${asset#"$source_dir/"}"
done < <(find "$source_dir" -type f ! -path '*/tests/*' ! -path '*/evidence/*' ! -name 'bench_*.py' \
        \( -name '*.py' -o -name '*.qml' -o -name '*.svg' -o -name qmldir -o -name '*.gbnf' \
        -o -name 'catalog.json' -o -name 'LICENSE*' \) -print0)
cat > "$stage/usr/bin/neinos-searchlight" <<'LAUNCH'
#!/bin/sh
set -eu
export QT_QUICK_CONTROLS_STYLE=Basic
exec /usr/bin/python3 -E -s -B /usr/share/neinos-kern/ui/launch.py "$@"
LAUNCH
chmod 755 "$stage/usr/bin/neinos-searchlight"
cat > "$stage/usr/share/applications/org.neinos.Searchlight.desktop" <<'APP'
[Desktop Entry]
Type=Application
Name=Searchlight
Exec=neinos-searchlight
Icon=org.neinos.Intelligence
Categories=Utility;
Terminal=false
StartupWMClass=org.neinos.Searchlight
APP
install -Dm644 "$repo/components/verification/kern/acceptance.py" "$stage/usr/share/neinos/qa/kern-acceptance.py"
install -Dm644 "$repo/components/verification/kern/installed_files.py" "$stage/usr/share/neinos/qa/kern-installed-files.py"
unit=neinos-kern-maintenance.service
install -Dm644 "$repo/packaging/$unit" "$stage/usr/lib/systemd/user/$unit"
install -d "$stage/usr/lib/systemd/user/neinos-delta-session.target.wants"
ln -s "../$unit" "$stage/usr/lib/systemd/user/neinos-delta-session.target.wants/$unit"
# Use stock compositor packages unless the caller supplies the calibrated private build.
optics=()
[[ -z ${NEINOS_WAYFIRE_DEBS:-} ]] || optics+=(--debs "$NEINOS_WAYFIRE_DEBS")
[[ -z ${NEINOS_WAYFIRE_PRIVATE_BASE:-} ]] || optics+=(--private-base "$NEINOS_WAYFIRE_PRIVATE_BASE")
python3 "$repo/components/liquid/materials/wayfire/stage.py" "$stage" "${optics[@]}"
model_id=${3:-}
if [[ "$edition" == complete ]]; then
    python3 - "$kern" "$model_id" "$4" <<'PY'
import hashlib
import json
from pathlib import Path
import shutil
import sys

models = Path(sys.argv[1]) / "models"
catalog = json.loads((models / "catalog.json").read_text())
license = catalog["license"]
with (models / license["file"]).open("rb") as stream:
    if hashlib.file_digest(stream, "sha256").hexdigest() != license["sha256"]:
        raise SystemExit("Packaged model license digest mismatch.")
candidates = {row["id"]: row for row in catalog["models"] if row["automatic"]}
if sys.argv[2] not in candidates:
    raise SystemExit("Select a catalog candidate eligible for automatic local activation.")
candidate = candidates[sys.argv[2]]
target = models / candidate["filename"]
with Path(sys.argv[3]).open("rb") as source, target.open("xb") as output:
    shutil.copyfileobj(source, output, length=1024 * 1024)
with target.open("rb") as stream:
    if target.stat().st_size != candidate["bytes"] or hashlib.file_digest(stream, "sha256").hexdigest() != candidate["sha256"]:
        raise SystemExit("Staged weights failed size or SHA-256 verification.")
PY
fi
printf '{"name":"neinOS KERN","edition":"%s","source_commit":"%s","model_id":"%s","synthesis_profile":"%s","base_sha256":"%s"}\n' \
    "$edition" "$(git -C "$repo" rev-parse HEAD)" "$model_id" "$profile" \
    9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9 > "$kern/release.json"
find "$stage" \( -type f -o -type d \) -exec chmod a+rX -- {} +
mv -nT -- "$stage" "$dest"
[[ ! -e "$stage" ]]
