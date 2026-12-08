#!/bin/sh
set -eu
source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=${DESTDIR:-}${PREFIX:-/usr/local}
install -Dm755 "$source_dir/neinos-liquid" "$root/bin/neinos-liquid"
install -Dm644 "$source_dir/palette.py" "$root/share/neinos-palette/palette.py"
install -Dm644 "$source_dir/Palette.qml" "$root/share/neinos-palette/Palette.qml"
for asset in "$source_dir"/assets/*.svg; do
    install -Dm644 "$asset" "$root/share/neinos-palette/assets/${asset##*/}"
done
install -Dm644 "$source_dir/org.neinos.Palette.desktop" "$root/share/applications/org.neinos.Palette.desktop"
install -Dm644 "$source_dir/assets/neinos.svg" "$root/share/icons/hicolor/scalable/apps/org.neinos.Palette.svg"
