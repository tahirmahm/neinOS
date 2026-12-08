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
install -Dm755 "$source_dir/neinos-shell" "$root/bin/neinos-shell"
install -Dm644 "$source_dir/org.neinos.Controls.desktop" "$root/share/applications/org.neinos.Controls.desktop"
find "$source_dir/shell" -type f ! -path '*/__pycache__/*' | while IFS= read -r asset; do
    mode=644
    if [ -x "$asset" ]; then mode=755; fi
    install -Dm"$mode" "$asset" "$root/share/neinos-shell/${asset#"$source_dir/shell/"}"
done
icon_theme="$root/share/icons/neinos-symbols"
install -Dm644 "$source_dir/shell/assets/theme-index.theme" "$icon_theme/index.theme"
icon() {
    install -Dm644 "$source_dir/shell/assets/$1.svg" "$icon_theme/scalable/apps/$2.svg"
}
icon files thunar
icon files org.xfce.Thunar
icon browser firefox-esr
icon browser firefox
icon terminal foot
icon editor mousepad
icon editor org.xfce.mousepad
icon mark-dark org.neinos.Palette
icon settings org.neinos.Controls
