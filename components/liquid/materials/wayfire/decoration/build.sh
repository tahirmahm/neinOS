#!/bin/sh
# Build the private Wayfire 0.9.0 decoration plugin without modifying packaged libraries.
set -eu
[ "$#" -eq 2 ] || { echo "Usage: $0 WAYFIRE_SOURCE OUTPUT_DIRECTORY" >&2; exit 2; }
src=$(cd "$1/plugins/decor" && pwd)
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$2"
out=$(cd "$2" && pwd)
cxx=${CXX:-c++}
arch=$("$cxx" -dumpmachine)
root=${WAYFIRE_SYSROOT:-}
if [ -z "$root" ]; then
    [ "$(dpkg-query -W -f='${Version}' wayfire-dev)" = 0.9.0-5 ] || { echo "Expected Debian wayfire-dev 0.9.0-5" >&2; exit 1; }
fi
inc="$root/usr/include"
lib="$root/usr/lib/$arch"
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
cd "$temp"
cp "$src"/*.cpp "$src"/*.hpp .
sha256sum --check "$here/upstream.sha256"
patch --batch --fuzz=0 -p1 < "$here/traffic-lights.patch"
"$cxx" -std=c++17 -O2 -fPIC -shared -DWLR_USE_UNSTABLE \
   -I"$inc" -I"$inc/$arch" -I"$inc/wayfire" -I"$inc/wlroots-0.18" -I"$inc/libdrm" \
   -I"$inc/pixman-1" -I"$inc/libxml2" -I"$inc/libevdev-1.0" -I"$inc/pango-1.0" \
   -I"$inc/cairo" -I"$inc/harfbuzz" -I"$inc/glib-2.0" -I"$lib/glib-2.0/include" \
   -I"$inc/freetype2" ./*.cpp -L"$lib" -lpangocairo-1.0 -lpango-1.0 -lcairo -lgobject-2.0 \
   -o libdecoration.so
install -m 755 libdecoration.so "$out/libdecoration.so"
