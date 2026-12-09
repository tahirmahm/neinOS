#!/bin/sh
# Run inside an isolated real Wayland compositor and retain both kinds of pixels.
set -eu
if [ "$#" -ne 1 ]; then
    printf 'Usage: %s CAPTURE_DIRECTORY\n' "$0" >&2
    exit 2
fi
here=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
mkdir -p "$1"
captures=$(CDPATH= cd -- "$1" && pwd)
scratch=$(mktemp -d)
comp=
backdrop=
app=
cleanup() {
    for child in "$app" "$backdrop" "$comp"; do
        if [ -n "$child" ]; then
            kill "$child" 2>/dev/null || true
            wait "$child" 2>/dev/null || true
        fi
    done
    rm -rf -- "$scratch"
}
trap cleanup EXIT
mkdir -m 700 "$scratch/run" "$scratch/config" "$scratch/data" "$scratch/cache"
mkdir "$scratch/config/labwc"
install -Dm644 "$here/org.neinos.Gallery.desktop" "$scratch/data/applications/org.neinos.Gallery.desktop"
install -Dm644 "$here/icons/mark-dark.svg" "$scratch/data/icons/hicolor/scalable/apps/org.neinos.Palette.svg"
export XDG_RUNTIME_DIR="$scratch/run" XDG_CONFIG_HOME="$scratch/config" XDG_DATA_HOME="$scratch/data"
export XDG_CACHE_HOME="$scratch/cache"
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1 WLR_HEADLESS_OUTPUTS=1
unset WAYLAND_DISPLAY DISPLAY
labwc -C "$scratch/config/labwc" > "$captures/compositor.log" 2>&1 &
comp=$!
for attempt in $(seq 1 50); do
    [ ! -S "$XDG_RUNTIME_DIR/wayland-0" ] || break
    kill -0 "$comp"
    sleep .1
done
export WAYLAND_DISPLAY=wayland-0 QT_QPA_PLATFORM=wayland QT_QUICK_BACKEND=software
swaybg -i "$here/wallpaper.jpg" -m fill > "$captures/backdrop.log" 2>&1 &
backdrop=$!
python=${NEINOS_QT_PYTHON:-python3}
for scale in 1 1.25 1.5; do
    testdir="$captures/scale-$scale"
    mkdir -p "$testdir"
    wlr-randr --output HEADLESS-1 --custom-mode 1440x900 --scale "$scale"
    wlr-randr --json > "$testdir/output.json"
    "$python" "$here/tests/gallery_states.py" --capture "$testdir" > "$testdir/states.json"
    "$python" "$here/launch.py" > "$testdir/gallery.log" 2>&1 &
    app=$!
    for attempt in $(seq 1 50); do
        if wlrctl toplevel find app_id:org.neinos.Gallery; then break; fi
        kill -0 "$app"
        sleep .1
    done
    wlrctl toplevel find app_id:org.neinos.Gallery
    sleep .3
    grim "$testdir/native-desktop.png"
    kill "$app"
    wait "$app" 2>/dev/null || true
    app=
    cat "$testdir/states.json"
done
