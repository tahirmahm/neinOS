#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail

if [[ $# != 3 ]]; then
    printf 'Usage: %s LOCAL_DEBIAN_ROOT PREPARED_KWIN_SOURCE OUTPUT_PLUGIN\n' "$0" >&2
    exit 2
fi

root=$(realpath -e "$1")
source_dir=$(realpath -e "$2")
plugin=$(realpath -m "$3")
triple=$(gcc -dumpmachine)
qt="$root/usr/include/$triple/qt6"
libraries="$root/usr/lib/$triple"
moc="$root/usr/lib/qt6/libexec/moc"
rcc="$root/usr/lib/qt6/libexec/rcc"
config_compiler="$root/usr/lib/libexec/kf6/kconfig_compiler_kf6"

includes=(-I"$source_dir" -I"$root/usr/include" -I"$root/usr/include/$triple"
          -I"$root/usr/include/kwin" -I"$root/usr/include/KDecoration3" -I"$qt")
for path in "$qt"/Qt* "$root/usr/include/KF6/"*; do
    if [[ -d "$path" ]]; then
        includes+=(-I"$path")
    fi
done

cd "$source_dir"
export LD_LIBRARY_PATH="$libraries${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
"$config_compiler" blur.kcfg blurconfig.kcfgc
"$rcc" --name nein_trial blur.qrc -o qrc_nein_trial.cpp
"$moc" "${includes[@]}" blur.h -o moc_blur.cpp
"$moc" "${includes[@]}" main.cpp -o main.moc
mkdir -p "$(dirname "$plugin")"
g++ -std=c++20 -O1 -g0 -fPIC -fvisibility=hidden -shared "${includes[@]}" \
    -L"$libraries" -Wl,-rpath-link,"$libraries" \
    blur.cpp blurconfig.cpp main.cpp qrc_nein_trial.cpp \
    -lkwin -l:libKF6ConfigGui.so.6 -l:libKF6ConfigCore.so.6 -l:libKF6CoreAddons.so.6 \
    -l:libQt6Gui.so.6 -l:libQt6Core.so.6 -l:libQt6DBus.so.6 \
    -l:libkdecorations3.so.6 -l:libepoxy.so.0 \
    -o "$plugin"
