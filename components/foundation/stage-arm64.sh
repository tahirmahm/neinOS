#!/usr/bin/env bash
# Stage the application layer for the ARM64 Fedora KDE live image.
set -euo pipefail

if [[ $# != 4 ]]; then
    printf 'Usage: %s ARM64_BIN_DIRECTORY LIQUID_SOURCE DAEMON_UNIT NEW_STAGE_DIRECTORY\n' "$0" >&2
    exit 2
fi
bins=$(realpath -e -- "$1")
liquid=$(realpath -e -- "$2")
unit=$(realpath -e -- "$3")
destination=$4
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export LC_ALL=C
umask 022

programs=(neinosd)
if [[ -f "$bins/neinosctl" ]]; then
    programs+=(neinosctl)
fi
for bin in "${programs[@]}"; do
    machine=$(readelf -h "$bins/$bin" | awk -F ': *' '/^[[:space:]]*Machine:/ {print $2}')
    if [[ "$machine" != AArch64 ]]; then
        printf 'Expected an AArch64 ELF at %s\n' "$bins/$bin" >&2
        exit 1
    fi
done
grep -qx 'ExecStart=%h/.local/bin/neinosd' "$unit"
grep -qx 'WantedBy=graphical-session.target' "$unit"

mkdir -m 755 -- "$destination"
stage=$(realpath -e -- "$destination")
for bin in "${programs[@]}"; do
    install -Dm755 "$bins/$bin" "$stage/usr/bin/$bin"
done
units="$stage/usr/lib/systemd/user"
mkdir -p "$units/graphical-session.target.wants"
sed 's@^ExecStart=%h/.local/bin/neinosd$@ExecStart=/usr/bin/neinosd@' "$unit" > "$units/neinosd.service"
chmod 644 "$units/neinosd.service"
ln -s ../neinosd.service "$units/graphical-session.target.wants/neinosd.service"

DESTDIR="$stage" PREFIX=/usr "$liquid/install.sh"
python3 -m pip install --platform manylinux_2_39_aarch64 --implementation cp \
    --python-version 3.14 --only-binary=:all: --require-hashes --no-compile \
    --disable-pip-version-check --target "$stage/usr/lib/neinos/python" \
    --requirement "$script_dir/wheel-requirements-arm64.txt"
install -Dm644 "$script_dir/THIRD_PARTY.md" "$stage/usr/share/doc/neinos/THIRD_PARTY.md"

cat > "$stage/usr/bin/neinos-liquid" <<'LAUNCHER'
#!/usr/bin/sh
set -eu
export PYTHONPATH=/usr/lib/neinos/python
exec /usr/bin/python3 -s /usr/share/neinos-palette/palette.py "$@"
LAUNCHER
