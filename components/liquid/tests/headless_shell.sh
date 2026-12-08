#!/bin/sh
# Exercise real labwc, layer surfaces and Wayland apps with no intelligence daemon.
set -eu
if [ "${1:-}" != --inside ]; then
    [ "$#" -eq 1 ] || { echo "usage: $0 CAPTURE_DIRECTORY" >&2; exit 2; }
    mkdir -p "$1"
    capture_dir=$(CDPATH= cd -- "$1" && pwd)
    scratch=$(mktemp -d)
    trap 'rm -rf -- "$scratch"' EXIT
    mkdir -m700 "$scratch/runtime" "$scratch/data" "$scratch/config"
    export XDG_RUNTIME_DIR="$scratch/runtime" XDG_DATA_HOME="$scratch/data" XDG_CONFIG_HOME="$scratch/config"
    export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 WLR_HEADLESS_OUTPUTS=1
    unset WAYLAND_DISPLAY DISPLAY
    dbus-run-session "$0" --inside "$capture_dir"
    exit
fi
shift
capture_dir=$1
export WAYLAND_DISPLAY=wayland-0
env -u WAYLAND_DISPLAY neinos-shell session > "$capture_dir/session.log" 2>&1 &
compositor=$!
trap 'kill "$compositor" 2>/dev/null || true; wait "$compositor" 2>/dev/null || true' EXIT
await() {
    for attempt in $(seq 1 80); do
        if "$@"; then return 0; fi
        kill -0 "$compositor"
        sleep 0.1
    done
    printf 'Timed out awaiting %s\n' "$*" >&2
    tail -40 "$capture_dir/session.log" >&2
    return 1
}
assert_window() {
    wlrctl toplevel list | grep -iq -- "$1"
}
both_bars() {
    [ "$(grep -c 'Bar configured' "$capture_dir/session.log" || true)" -ge 2 ]
}
await test -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY"
await both_bars
wlr-randr --output HEADLESS-1 --custom-mode 1280x800
sleep .3
grim "$capture_dir/desktop.png"
test ! -S "$XDG_RUNTIME_DIR/neinos/core.sock"
printf '%s\n' 'PASS  Labwc drew both layer-shell bars with no Core socket'

neinos-shell open terminal > "$capture_dir/terminal.log" 2>&1 &
await assert_window foot
neinos-shell open files > "$capture_dir/files.log" 2>&1 &
await assert_window thunar
neinos-shell open editor > "$capture_dir/editor.log" 2>&1 &
await assert_window mousepad
neinos-shell activate terminal
await wlrctl toplevel find app_id:foot state:active
[ "$(wlrctl toplevel list | grep -c '^foot:')" -eq 1 ]
printf '%s\n' 'PASS  Dock activation focused the existing Foot window without duplication'
sleep .3
wlrctl toplevel list > "$capture_dir/toplevels.txt"
grim "$capture_dir/native-apps.png"
printf '%s\n' 'PASS  Foot, Thunar and Mousepad registered real windows without Core'

neinos-shell settings > "$capture_dir/controls.log" 2>&1 &
await assert_window 'Control Center'
sleep .3
grim "$capture_dir/control-center.png"
wlr-randr --json > "$capture_dir/outputs.json"
printf '%s\n' 'PASS  Native Control Center opened and Wayland reports a real output'

neinos-shell launcher > "$capture_dir/launcher.log" 2>&1 &
launcher=$!
sleep .5
kill -0 "$launcher"
grim "$capture_dir/launcher.png"
kill "$launcher"
printf '%s\n' 'PASS  Native application launcher opened'

wlr-randr --output HEADLESS-1 --custom-mode 1440x900 --scale 1
sleep .4
wlr-randr --json > "$capture_dir/outputs-1440x900.json"
grim "$capture_dir/desktop-1440x900.png"
wlr-randr --output HEADLESS-1 --scale 1.25
sleep .4
wlr-randr --json > "$capture_dir/outputs-fractional.json"
grim "$capture_dir/desktop-fractional.png"
wlr-randr --output HEADLESS-1 --custom-mode 2560x1600 --scale 2
sleep .4
wlr-randr --json > "$capture_dir/outputs-hidpi.json"
grim "$capture_dir/desktop-hidpi.png"
printf '%s\n' 'PASS  Native layer surfaces captured at 1440×900 at 100% and 125%, and 2560×1600 at 200%'
