#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
    echo "Usage: $0 ARCHITECTURE BINARY_DIRECTORY OUTPUT_DIRECTORY" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
architecture=$1
binaries=$2
output=$(realpath -m -- "$3")
case "$architecture" in
    x86_64) machine='Advanced Micro Devices X86-64' ;;
    aarch64) machine='AArch64' ;;
    *) echo "Unsupported architecture: $architecture" >&2; exit 2 ;;
esac
export LC_ALL=C
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-$(git -C "$root" log -1 --format=%ct)}"
mkdir -p "$output"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT

name="neinos-0.2-delta-linux-$architecture-runtime"
tree="$stage/$name"
mkdir -p "$tree"
for program in neinosd neinosctl; do
    readelf -h "$binaries/$program" |
        awk -F: -v expected="$machine" '$1 ~ /Machine/ {
            sub(/^[[:space:]]+/, "", $2)
            matches = ($2 == expected)
        } END { exit !matches }'
    install -Dm755 "$binaries/$program" "$tree/bin/$program"
done
cp "$root/LICENSE" "$root/README.md" "$root/RELEASE_NOTES.md" "$tree/"
install -Dm644 "$root/licenses/DAEMON-NOTICES.txt" "$tree/licenses/DAEMON-NOTICES.txt"
install -Dm644 "$root/licenses/README.md" "$tree/licenses/README.md"
rust_docs="$(rustc --print sysroot)/share/doc/rust"
install -Dm644 "$rust_docs/COPYRIGHT-library.html" "$tree/licenses/rust/COPYRIGHT-library.html"
cp -R "$rust_docs/licenses" "$tree/licenses/rust/"
rustc -vV > "$tree/licenses/rust/toolchain.txt"
install -Dm644 "$root/packaging/neinosd.service" "$tree/systemd/neinosd.service"
DESTDIR="$tree" PREFIX=/ "$root/components/liquid/install.sh"
cat > "$tree/INSTALL.txt" <<'TEXT'
This archive is a Linux user-space runtime development build. The palette needs
Python 3 and PySide6 (Qt Quick and SVG). Desktop shell assets require the
labwc/Waybar tools documented separately. The archive is not an OS installer.
In an existing graphical session, enter the extracted directory and install
the files for your user:

  mkdir -p ~/.local "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
  cp -a bin share ~/.local/
  cp systemd/neinosd.service "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/"
  systemctl --user daemon-reload
  systemctl --user enable neinosd.service
  systemctl --user restart neinosd.service
  ~/.local/bin/neinosctl system.ping '{}'
  ~/.local/bin/neinos-liquid

Keep bin and share together under ~/.local so the launcher can find its assets.
Inference and file indexing default to disabled. See README.md and the
source repository to configure an explicit project root and local provider.
TEXT
(
    cd "$stage"
    tar --sort=name --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 \
        --numeric-owner -cf - "$name" | gzip -n > "$output/$name.tar.gz"
)
(
    cd "$output"
    sha256sum "$name.tar.gz" > "$name.tar.gz.sha256"
)
