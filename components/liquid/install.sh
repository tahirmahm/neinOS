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
find "$source_dir/shell" -type f ! -path '*/shell/tests/*' ! -path '*/__pycache__/*' | while IFS= read -r asset; do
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

experience="$root/share/neinos-sprint3"
install -Dm755 "$source_dir/runtime/launch.sh" "$root/bin/neinos-experience"
install -Dm644 "$source_dir/../fabric/python/neinos_ipc.py" "$experience/runtime/neinos_ipc.py"
install -Dm644 "$source_dir/runtime/fonts/IBMPlexMono-Regular.ttf" \
    "$root/share/fonts/truetype/neinos/IBMPlexMono-Regular.ttf"
install -Dm644 "$source_dir/runtime/fonts/IBMPlexMono-OFL.txt" \
    "$root/share/doc/neinos/fonts/IBMPlexMono-OFL.txt"
for app in design materials settings intelligence workflows plugins; do
    [ -d "$source_dir/$app" ] || continue
    find "$source_dir/$app" -type f \
        ! -path '*/__pycache__/*' ! -path '*/materials/wayfire/*' ! -path '*/tests/*' ! -name '*.pyc' ! -name 'test_*.py' | while IFS= read -r asset; do
        install -Dm644 "$asset" "$experience/$app/${asset#"$source_dir/$app/"}"
    done
done

register_app() {
    app_id=$1
    name=$2
    command=$3
    picture=$4
    category=$5
    ln -sf neinos-experience "$root/bin/$command"
    install -Dm644 "$source_dir/shell/assets/$picture.svg" "$root/share/icons/hicolor/scalable/apps/$app_id.svg"
    cat > "$root/share/applications/$app_id.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=$name
Exec=$command
Icon=$app_id
Categories=$category;
Terminal=false
EOF
}

if [ -f "$experience/settings/launch.py" ]; then
    register_app org.neinos.Settings 'System Settings' neinos-system settings Settings
    printf '\nNoDisplay=true\n' >> "$root/share/applications/org.neinos.Controls.desktop"
fi
if [ -f "$experience/intelligence/launch.py" ]; then
    register_app org.neinos.Intelligence Intelligence neinos-intelligence mark-dark Utility
    register_app org.neinos.AgentManager Agents neinos-agents mark-dark Utility
    printf '\nNoDisplay=true\n' >> "$root/share/applications/org.neinos.Palette.desktop"
    if [ -f "$source_dir/intelligence/neinos-model.service" ]; then
        install -Dm644 "$source_dir/intelligence/neinos-model.service" "$root/lib/systemd/user/neinos-model.service"
    fi
fi
if [ -f "$experience/workflows/launch.py" ]; then
    register_app org.neinos.Workflows Workflows neinos-workflows workspaces Utility
    register_app org.neinos.LiveProjects 'Live Projects' neinos-live-projects files Utility
fi
if [ -f "$experience/plugins/launch.py" ]; then
    register_app org.neinos.Plugins Plugins neinos-plugins settings Settings
    install -Dm644 "$source_dir/../fabric/examples/normalize-whitespace.json" \
        "$experience/plugins/normalize-whitespace.json"
fi
if [ -f "$experience/design/launch.py" ]; then
    ln -sf neinos-experience "$root/bin/neinos-gallery"
fi
if [ -f "$experience/materials/probe.py" ]; then
    ln -sf neinos-experience "$root/bin/neinos-materials"
fi
