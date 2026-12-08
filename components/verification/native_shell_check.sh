#!/usr/bin/env bash
# Start a separately isolated native Wayland session. Run as an unprivileged user.
set -euo pipefail

if [[ $# != 3 ]]; then
    echo "Usage: $0 LIQUID_COMPONENT HOST_PROGRAM_PREFIX NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi
liquid=$(realpath -e -- "$1")
programs=$(realpath -e -- "$2")
mkdir -m 700 -- "$3"
evidence=$(realpath -e -- "$3")
sandbox=$(mktemp -d)
trap 'rm -rf -- "$sandbox"' EXIT
DESTDIR="$sandbox/install" PREFIX=/usr "$liquid/install.sh"
export HOME="$sandbox/home"
export XDG_RUNTIME_DIR="$sandbox/runtime"
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_DATA_HOME="$HOME/.local/share"
export XDG_CACHE_HOME="$HOME/.cache"
export XDG_DATA_DIRS="$sandbox/install/usr/share:$programs/share:/usr/local/share:/usr/share"
export PATH="$sandbox/install/usr/bin:$programs/bin:/usr/bin:/bin"
if [[ -n ${NEINOS_QA_INTERACTION_TOOLS:-} ]]; then
    export PATH="$NEINOS_QA_INTERACTION_TOOLS:$PATH"
    NEINOS_QA_DRIVER=$(realpath -e -- "$(dirname -- "$0")/native_interactions.sh")
    export NEINOS_QA_DRIVER
fi
library_dir="$programs/lib/$(uname -m)-linux-gnu"
export LD_LIBRARY_PATH="$library_dir${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export WLR_XWAYLAND="$programs/bin/Xwayland"
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 WLR_HEADLESS_OUTPUTS=1
export GDK_BACKEND=wayland XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=neinOS
unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
mkdir -m 700 -- "$HOME" "$XDG_RUNTIME_DIR"
cd "$HOME"
export NEINOS_VERIFICATION_OUTPUT="$evidence"

# No API backend or fixtures are installed in the native shell session.
timeout --kill-after=5 120 dbus-run-session -- bash -euo pipefail -c '
output=$NEINOS_VERIFICATION_OUTPUT
compositor=
client=
cleanup() {
    if [[ -n "$client" ]]; then kill "$client" 2>/dev/null || true; fi
    if [[ -n "$compositor" ]]; then kill "$compositor" 2>/dev/null || true; fi
}
trap cleanup EXIT
neinos-shell session > "$output/session.log" 2>&1 &
compositor=$!
for _ in {1..120}; do
    if [[ -S "$XDG_RUNTIME_DIR/wayland-0" ]]; then break; fi
    if ! kill -0 "$compositor" 2>/dev/null; then
        echo "native compositor exited early" >&2
        exit 1
    fi
    sleep 0.1
done
export WAYLAND_DISPLAY=wayland-0
test -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY"
for _ in {1..80}; do
    if wlr-randr --json > "$output/outputs.json" 2> "$output/output-error.log"; then break; fi
    sleep 0.1
done
python3 - "$output/outputs.json" <<\PY
import json
import sys
from pathlib import Path
assert any(output["enabled"] for output in json.loads(Path(sys.argv[1]).read_text())), "no active Wayland output"
PY

# Give layer surfaces time to map at the fresh signal.
sleep 1
grim "$output/desktop.png"
for item in launcher settings files terminal editor; do
    case "$item" in
        launcher|settings) args=("$item") ;;
        *) args=(open "$item") ;;
    esac
    neinos-shell "${args[@]}" > "$output/$item.log" 2>&1 &
    client=$!
    sleep 1
    if ! kill -0 "$client" 2>/dev/null; then
        client=
        echo "neinos-shell $item failed to remain live; see $output/$item.log" >&2
        exit 1
    fi
    grim "$output/$item.png"
    kill "$client" 2>/dev/null || true
    wait "$client" || true
    client=
done
if [[ -n ${NEINOS_QA_DRIVER:-} ]]; then
    "$NEINOS_QA_DRIVER" "$output"
fi
'
python3 - "$evidence" <<'PY'
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
result = {"kind": "native Wayland renderer in host headless labwc", "architecture": os.uname().machine,
          "renderer": "wlroots pixman", "images": {}}
root = Path(sys.argv[1])
static_names = ["desktop", "launcher", "settings", "files", "terminal", "editor"]
names = list(static_names)
if (root / "editor-readback.txt").is_file():
    names += ["launcher-shortcut", "editor-saved", "firefox-page", "firefox-reopen"]
for name in names:
    data = (root / f"{name}.png").read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 1024:
        raise RuntimeError(f"invalid capture: {name}")
    width, height = struct.unpack(">II", data[16:24])
    result["images"][name] = {
        "width": width, "height": height, "sha256": hashlib.sha256(data).hexdigest(),
    }
digests = {result["images"][name]["sha256"] for name in static_names}
if len(digests) != len(static_names):
    raise RuntimeError("two named native captures show identical framebuffer bytes")
(root / "native-shell.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
PY
