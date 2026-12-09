#!/usr/bin/env bash
# Stage just the desktop and Searchlight presentation files for the EC2 updater.
set -euo pipefail
test "$#" = 2 || { echo "Usage: $0 NEW_STAGE ARM64_DECORATION_SO" >&2; exit 2; }
source_root=$(cd "$(dirname "$0")/../.." && pwd)
test ! -e "$1"
mkdir -p "$1"
stage=$(realpath "$1")
DESTDIR="$stage" PREFIX=/usr "$source_root/components/liquid/install.sh"
for name in KButton.qml Entry.qml Copy.qml Searchlight.qml CommandPage.qml launch.py TrafficLights.qml; do
    install -Dm644 "$source_root/components/kern/ui/$name" "$stage/usr/share/neinos-kern/ui/$name"
done
test "$(readelf -h "$2" | awk '/Machine:/ {print $2}')" = AArch64
install -Dm755 "$2" "$stage/usr/lib/neinos/wayfire/decoration/libdecoration.so"
