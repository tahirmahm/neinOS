#!/bin/sh
# Build a private Wayfire 0.9.0 blur-base variant. It is selected per process.
set -eu
if [ "$#" -ne 2 ]; then
    echo 'Usage: build-refractor.sh WAYFIRE_0.9.0_SOURCE OUTPUT_DIRECTORY' >&2
    exit 2
fi
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
source_tree=$(CDPATH= cd -- "$1" && pwd)
mkdir -p "$2"
output=$(CDPATH= cd -- "$2" && pwd)
headers=${WAYFIRE_INCLUDE_ROOT:-/usr/include}
compiler=${CXX:-c++}
if [ -z "${WAYFIRE_INCLUDE_ROOT:-}" ]; then
    test "$(dpkg-query -W -f='${Version}' wayfire-dev)" = '0.9.0-5' || {
        echo 'This variant was tested with Debian wayfire-dev 0.9.0-5.' >&2
        exit 1
    }
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
trap 'exit 1' HUP INT TERM
mkdir -p "$work/plugins/blur"
for unit in blur.hpp blur-base.cpp box.cpp gaussian.cpp kawase.cpp bokeh.cpp; do
    cp "$source_tree/plugins/blur/$unit" "$work/plugins/blur/$unit"
done
cd "$work"
sha256sum --check "$here/upstream.sha256"
patch --batch --fuzz=0 -p1 < "$here/refract.patch"
"$compiler" -std=c++17 -O2 -fPIC -shared -DWLR_USE_UNSTABLE \
    -I"$headers" -I"$headers/wlroots-0.18" -I"$headers/libdrm" \
    -I"$headers/pixman-1" -I"$headers/libxml2" -I"$headers/libevdev-1.0" -I"$headers/wayfire" \
    -Wl,-soname,libwayfire-blur-base.so plugins/blur/*.cpp -o libwayfire-blur-base.so
install -m 0755 libwayfire-blur-base.so "$output/"
install -m 0644 "$here/LICENSE-Wayfire" "$output/"
