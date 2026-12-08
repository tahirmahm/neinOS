#!/usr/bin/env bash
# Install an updated trusted shell/runtime layer in a disposable child of the sealed platform.
set -euo pipefail

if [[ $# != 4 ]]; then
    printf 'Usage: %s SEALED_PLATFORM_QCOW2 STAGED_ROOT NEW_OUTPUT_QCOW2 NEW_BUILD_DIRECTORY\n' "$0" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
platform=$(realpath -e -- "$1")
stage=$(realpath -e -- "$2")
output=$(realpath -m -- "$3")
[[ ! -e "$output" && -x "$stage/usr/bin/neinosd" && -x "$stage/usr/bin/neinos-shell" ]]
mkdir -m 700 -- "$4"
build=$(realpath -e -- "$4")
umask 022
mkdir -p "$build/seed" "$build/layer"
cp -a -- "$root/delta-root/." "$build/layer/"
for layer in usr etc; do
    if [[ -d "$stage/$layer" ]]; then
        cp -a -- "$stage/$layer" "$build/layer/"
    fi
done
# Normalize read/search access for the installed system files even under a private host umask.
find "$build/layer" \( -type d -o -type f \) -exec chmod a+rX -- {} +
tar --sort=name --numeric-owner --owner=0 --group=0 -cf "$build/seed/runtime.tar" -C "$build/layer" .
(
    cd -- "$build/seed"
    sha256sum runtime.tar > SHA256SUMS
)
# Optional trusted archives for a platform composed before these packages were added.
add_compat_package() {
    local package=$1 digest=$2
    if [[ -f "$stage/packages/$package" ]]; then
        install -m 644 "$stage/packages/$package" "$build/seed/$package"
        (
            cd -- "$build/seed"
            printf '%s  %s\n' "$digest" "$package" | sha256sum --check
            printf '%s  %s\n' "$digest" "$package" >> SHA256SUMS
        )
    fi
}
add_compat_package wlrctl_0.2.2-2_arm64.deb 0e225506d855c1315e514dacd0d1a8550146fe4a3163976eba7aec4e54413075
add_compat_package librsvg2-common_2.60.0+dfsg-1+deb13u1_arm64.deb c7a7da91316697e7f526a136d0a33ec9affdb648ebc8fa91d6f8d398f59a77dc
cp -- "$root/refresh-delta-guest.sh" "$build/seed/install.sh"
xorriso -as mkisofs -quiet -V NEINOSBUILD -J -R -o "$build/seed.iso" "$build/seed"

# Read the kernel and initramfs from the sealed ext4 partition without mounting
# it. This provider-only boot enters an explicit local recovery shell in a
# disposable guest. The output's later verification uses normal EFI/GRUB.
qemu-img convert -O raw "$platform" "$build/platform.raw"
root_lba=$(python3 - "$build/platform.raw" <<'PY'
import struct
import sys
import uuid
with open(sys.argv[1], "rb") as stream:
    stream.seek(1024)
    root = stream.read(128)
if uuid.UUID(bytes_le=root[:16]) != uuid.UUID("b921b045-1df0-41c3-af44-4c6f280d3fae"):
    raise SystemExit("Expected a Linux filesystem in first GPT entry")
print(struct.unpack_from("<Q", root, 32)[0])
PY
)
dd if="$build/platform.raw" of="$build/platform-root.raw" bs=1M iflag=skip_bytes \
    skip="$((root_lba * 512))" conv=sparse status=none
rm -- "$build/platform.raw"
kernel=$(debugfs -R 'ls -p /boot' "$build/platform-root.raw" 2>/dev/null |
    awk -F / '$6 ~ /^vmlinuz-.*-arm64$/ && $6 !~ /-cloud-arm64$/ {print $6}' |
    sort -V | tail -1)
[[ "$kernel" =~ ^vmlinuz-[a-zA-Z0-9.+~-]+-arm64$ ]]
debugfs -R "dump /boot/$kernel $build/linux" "$build/platform-root.raw"
debugfs -R "dump /boot/initrd.img-${kernel#vmlinuz-} $build/initrd" "$build/platform-root.raw"
[[ -s "$build/linux" && -s "$build/initrd" ]]
rm -- "$build/platform-root.raw"
qemu-img create -f qcow2 -F qcow2 -b "$platform" "$build/refresh.qcow2"

NEINOS_DELTA_REFRESH_KERNEL="$build/linux" NEINOS_DELTA_REFRESH_INITRD="$build/initrd" \
    "$root/run-delta-arm64-vm.sh" "$build/refresh.qcow2" "$build/guest" "$build/seed.iso" &
vm=$!
trap 'kill "$vm" 2>/dev/null || :' EXIT
python3 "$root/refresh-delta-console.py" "$build/guest/tty.sock"
wait "$vm"
grep -a -q '^DELTA_RUNTIME_STAGE_PASS' "$build/guest/serial.log"
trap - EXIT

mkdir -p -- "$(dirname -- "$output")"
temporary=$(mktemp --tmpdir="$(dirname -- "$output")" .neinos-delta-stage.XXXXXXXX)
trap 'rm -f -- "$temporary"' EXIT
qemu-img convert -c -O qcow2 "$build/refresh.qcow2" "$temporary"
qemu-img check "$temporary"
mv -nT -- "$temporary" "$output"
[[ ! -e "$temporary" ]]
(
    cd -- "$(dirname -- "$output")"
    sha256sum -- "$(basename -- "$output")" > "$(basename -- "$output").sha256"
)
