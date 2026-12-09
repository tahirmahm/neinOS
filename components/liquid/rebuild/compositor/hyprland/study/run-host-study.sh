#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 || -e $1 ]]; then
    printf 'Usage: %s NEW_EVIDENCE_DIRECTORY\n' "$0" >&2
    exit 2
fi

evidence=$(realpath -m -- "$1")
here=$(cd -- "$(dirname -- "$0")" && pwd)
wallpaper=$(realpath -e -- "$here/../../../../design/wallpaper.jpg")
prefix=${NEINOS_TRIAL_HOST_PREFIX:-/workspace/work/liquid-tools/delta/sys}
shell_prefix=${NEINOS_TRIAL_SHELL_PREFIX:-/workspace/work/sprint3/desktop-tools/install}
python=${NEINOS_TRIAL_PYTHON:-/workspace/work/liquid-tools/venv/bin/python}
pointer_source=${NEINOS_TRIAL_POINTER:-/workspace/work/sprint3/desktop-tools/pointer.py}

mkdir -m 700 -p -- "$evidence" "$evidence/runtime" "$evidence/config" "$evidence/cache" "$evidence/data"
export PATH="$shell_prefix/usr/bin:$prefix/usr/bin:/usr/bin:/bin"
export LD_LIBRARY_PATH="$prefix/usr/lib/x86_64-linux-gnu"
export XDG_RUNTIME_DIR="$evidence/runtime" XDG_CONFIG_HOME="$evidence/config"
export XDG_DATA_HOME="$evidence/data" XDG_CACHE_HOME="$evidence/cache"
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_HEADLESS_OUTPUTS=1 WLR_LIBINPUT_NO_DEVICES=1
export WLR_XWAYLAND="$prefix/usr/bin/Xwayland"
export QT_QPA_PLATFORM=wayland QT_QUICK_BACKEND=software GDK_BACKEND=wayland
unset DISPLAY WAYLAND_DISPLAY

cat > "$evidence/config/rc.xml" <<'XML'
<?xml version="1.0"?>
<labwc_config>
  <windowRules>
    <windowRule identifier="org.neinos.DockStudy">
      <action name="MoveTo" x="492" y="729" />
    </windowRule>
  </windowRules>
</labwc_config>
XML

labwc -C "$evidence/config" > "$evidence/labwc.log" 2>&1 &
compositor=$!
background=
study=
cleanup() {
    if [[ -n $study ]]; then kill "$study" 2>/dev/null || true; fi
    if [[ -n $background ]]; then kill "$background" 2>/dev/null || true; fi
    kill "$compositor" 2>/dev/null || true
    wait "$compositor" 2>/dev/null || true
}
trap cleanup EXIT

export WAYLAND_DISPLAY=wayland-0
for _ in {1..100}; do
    [[ -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ]] && break
    kill -0 "$compositor"
    sleep .05
done
wlr-randr --output HEADLESS-1 --custom-mode 1280x800
wlr-randr --json > "$evidence/wayland-output.json"
swaybg -i "$wallpaper" -m fill > "$evidence/wallpaper.log" 2>&1 &
background=$!
"$python" "$here/launch-study.py" > "$evidence/dock.log" 2>&1 &
study=$!

for _ in {1..100}; do
    wlrctl toplevel find app_id:org.neinos.DockStudy && break
    kill -0 "$study"
    sleep .05
done
wlrctl toplevel find app_id:org.neinos.DockStudy
sleep .3
grim "$evidence/dock-host-baseline.png"

sed "s|Path('/workspace/work/sprint3/desktop-tools/runtime')|Path(r'$XDG_RUNTIME_DIR')|" "$pointer_source" > "$evidence/pointer.py"
"$python" "$evidence/pointer.py" click 617 756
for _ in {1..100}; do
    wlrctl toplevel find app_id:foot state:active && break
    kill -0 "$study"
    sleep .05
done
wlrctl toplevel find app_id:foot state:active
grim "$evidence/dock-host-terminal.png"

ps -p "$compositor","$study" -o comm=,rss= > "$evidence/resident-kib.txt"
labwc --version > "$evidence/compositor-version.txt" 2>&1
sha256sum "$evidence/dock-host-baseline.png" "$evidence/dock-host-terminal.png" > "$evidence/screenshots.sha256"
printf 'Native dock opened and focused its Wayland terminal.\n'
