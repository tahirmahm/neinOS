#!/usr/bin/env bash
# Install into a disposable writable QEMU overlay and flatten the provisioned system.
set -euo pipefail

if [[ $# != 5 ]]; then
    printf 'Usage: %s VERIFIED_BASE_QCOW2 VERIFIED_DEB_CACHE STAGED_ROOT NEW_OUTPUT_QCOW2 NEW_BUILD_DIRECTORY\n' "$0" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
base=$(realpath -e -- "$1")
packages=$(realpath -e -- "$2")
stage=$(realpath -e -- "$3")
output=$(realpath -m -- "$4")
[[ ! -e "$output" && -d "$stage" ]]
digest=0a988a8c6374247b5abc5e960978ad9490e4132b1b8d2668f8b05db09f03bf7316c8df4d93125ac19f99085fd80e096f964a94e638d1738d999620b39e499e58
printf '%s  %s\n' "$digest" "$base" | sha512sum --check
mkdir -m 700 -- "$5"
build=$(realpath -e -- "$5")
seed="$build/seed"
umask 022
mkdir -p "$seed/debs" "$build/root"
# SHA256SUMS defines the seed package allowlist. Check the staged copies,
# so a cache pathname or contents changed during copying cannot reach APT
# unless the bytes in the seed still match the listed digest.
python3 - "$packages" "$seed/debs" <<'PYTHON'
import os
from pathlib import Path
import re
import shutil
import stat
import sys


def open_regular(directory, name):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    stream = os.fdopen(os.open(name, flags, dir_fd=directory), "rb")
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close()
        raise ValueError(f"Expected a regular cache file: {name}")
    return stream


cache = os.open(sys.argv[1], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
stage = Path(sys.argv[2])
record = re.compile(rb"[0-9a-f]{64}  ([A-Za-z0-9][A-Za-z0-9+_.~-]{0,250}[.]deb)\n")
try:
    entries = {}
    with open_regular(cache, "SHA256SUMS") as manifest:
        for index, line in enumerate(manifest, 1):
            match = record.fullmatch(line)
            if not match:
                raise ValueError(f"Invalid package checksum record at line {index}")
            name = match[1].decode("ascii")
            if name in entries:
                raise ValueError(f"Duplicate package in checksum manifest: {name}")
            entries[name] = line
    if not entries:
        raise ValueError("Package checksum manifest is empty")

    with (stage / "SHA256SUMS").open("xb") as manifest:
        for name, line in entries.items():
            with open_regular(cache, name) as source, (stage / name).open("xb") as target:
                shutil.copyfileobj(source, target)
            manifest.write(line)
finally:
    os.close(cache)
PYTHON
(
    cd -- "$seed/debs"
    sha256sum --check --strict SHA256SUMS
    dpkg-scanpackages --multiversion . /dev/null > Packages
)
cp -a -- "$root/delta-root/." "$build/root/"
for layer in usr etc; do
    if [[ -d "$stage/$layer" ]]; then
        cp -a -- "$stage/$layer" "$build/root/"
    fi
done
# Refuse to emit a branded desktop when the caller supplied no shell or daemon.
if [[ ${NEINOS_DELTA_BASE_ONLY:-0} != 1 ]]; then
    [[ -x "$build/root/usr/bin/neinos-shell" && -x "$build/root/usr/bin/neinosd" ]]
fi
# Normalize read/search access for the installed system files even under a private host umask.
find "$build/root" \( -type d -o -type f \) -exec chmod a+rX -- {} +
tar --sort=name --numeric-owner --owner=0 --group=0 -cf "$seed/delta-stage.tar" -C "$build/root" .
cp -- "$root/provision-delta-guest.sh" "$root/delta-packages.txt" "$seed/"
cat > "$seed/meta-data" <<'META'
instance-id: neinos-delta-provision
local-hostname: neinos-builder
META
cat > "$seed/user-data" <<'CLOUD'
#cloud-config
users: []
ssh_pwauth: false
ssh_deletekeys: true
ssh_genkeytypes: []
disable_root: true
runcmd:
  - [mkdir, -p, /run/neinos-seed]
  - [mount, -o, "ro,nosuid,nodev", /dev/disk/by-label/cidata, /run/neinos-seed]
  - [/bin/bash, /run/neinos-seed/provision-delta-guest.sh]
CLOUD

xorriso -as mkisofs -quiet -V cidata -J -R -o "$build/seed.iso" "$seed"
qemu-img create -f qcow2 -F qcow2 -b "$base" "$build/provision.qcow2"
qemu-img resize "$build/provision.qcow2" 8G
"$root/run-delta-arm64-vm.sh" "$build/provision.qcow2" "$build/guest" "$build/seed.iso"
grep -a -q '^DELTA_PROVISION_PASS' "$build/guest/serial.log"

mkdir -p -- "$(dirname -- "$output")"
temporary=$(mktemp --tmpdir="$(dirname -- "$output")" .neinos-delta-stage.XXXXXXXX)
trap 'rm -f -- "$temporary"' EXIT
qemu-img convert -c -O qcow2 "$build/provision.qcow2" "$temporary"
qemu-img check "$temporary"
mv -nT -- "$temporary" "$output"
[[ ! -e "$temporary" ]]
(
    cd -- "$(dirname -- "$output")"
    sha256sum -- "$(basename -- "$output")" > "$(basename -- "$output").sha256"
)
