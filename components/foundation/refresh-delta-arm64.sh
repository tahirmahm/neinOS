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
[[ ! -e "$output" && -x "$stage/usr/bin/neinos-shell" ]]
if [[ ${NEINOS_KERN_BUILD:-0} == 1 ]]; then
    [[ -x "$stage/usr/bin/neinos-searchlight" ]]
else
    [[ -x "$stage/usr/bin/neinosd" ]]
fi
mkdir -m 700 -- "$4"
build=$(realpath -e -- "$4")
umask 022
compact_build=0
if [[ ${NEINOS_KERN_BUILD:-0} == 1 && ${NEINOS_KERN_COMPACT_BUILD:-0} == 1 ]]; then
    compact_build=1
fi
mkdir -p "$build/seed" "$build/layer"
cp -a -- "$root/delta-root/." "$build/layer/"
if [[ ${NEINOS_SPRINT3_BUILD:-0} == 1 ]]; then
    cp -a -- "$root/sprint3-root/." "$build/layer/"
    touch "$build/seed/sprint3"
fi
if [[ ${NEINOS_KERN_BUILD:-0} == 1 ]]; then
    cp -a -- "$root/sprint3-root/." "$build/layer/"
    touch "$build/seed/kern"
fi
for layer in usr etc; do
    if [[ -d "$stage/$layer" ]]; then
        if [[ $compact_build == 1 && $layer == usr ]]; then
            # The checked GGUF is added from its staged path below. The entire model
            # travels to the installer exactly once without an extra working copy.
            tar --exclude='usr/share/neinos-kern/models/*.gguf' -C "$stage" -cf - usr |
                tar -C "$build/layer" -xf -
        else
            cp -a -- "$stage/$layer" "$build/layer/"
        fi
    fi
done
# Normalize read/search access for the installed system files even under a private host umask.
find "$build/layer" \( -type d -o -type f \) -exec chmod a+rX -- {} +
tar --sort=name --numeric-owner --owner=0 --group=0 -cf "$build/seed/runtime.tar" -C "$build/layer" .
if [[ $compact_build == 1 ]]; then
    for model in "$stage"/usr/share/neinos-kern/models/*.gguf; do
        [[ -f "$model" ]] || continue
        tar --numeric-owner --owner=0 --group=0 -rf "$build/seed/runtime.tar" -C "$stage" "${model#"$stage/"}"
    done
fi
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
package_index=
if [[ ${NEINOS_KERN_BUILD:-0} == 1 ]]; then
    package_index="$root/../liquid/materials/wayfire/arm64-packages.sha256"
elif [[ ${NEINOS_SPRINT3_BUILD:-0} == 1 ]]; then
    package_index="$root/sprint3-packages.sha256"
fi
if [[ -n "$package_index" ]]; then
    while read -r digest poolpath; do
        filename=${poolpath##*/}
        [[ "$filename" =~ ^[A-Za-z0-9+_.~-]+\.deb$ && "$digest" =~ ^[a-f0-9]{64}$ ]]
        [[ -f "$stage/packages/$filename" ]] || { printf 'Missing verified package %s\n' "$filename" >&2; exit 1; }
        add_compat_package "$filename" "$digest"
    done < "$package_index"
fi
cp -- "$root/refresh-delta-guest.sh" "$build/seed/install.sh"
xorriso -as mkisofs -quiet -V NEINOSBUILD -J -R -o "$build/seed.iso" "$build/seed"
if [[ $compact_build == 1 ]]; then
    rm -- "$build/seed/runtime.tar"
fi

# Read the kernel and initramfs from the sealed ext4 partition without mounting
# it. This provider-only boot enters an explicit local recovery shell in a
# disposable guest. The output's later verification uses normal EFI/GRUB.
raw="$build/platform.raw"
trap 'rm -f -- "$raw"' EXIT
qemu-img convert -O raw "$platform" "$raw"
root_lba=$(python3 - "$raw" <<'PY'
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
filesystem="$raw?offset=$((root_lba * 512))"
kernel=$(debugfs -R 'ls -p /boot' "$filesystem" 2>/dev/null |
    awk -F / '$6 ~ /^vmlinuz-.*-arm64$/ && $6 !~ /-cloud-arm64$/ {print $6}' |
    sort -V | tail -1)
[[ "$kernel" =~ ^vmlinuz-[a-zA-Z0-9.+~-]+-arm64$ ]]
debugfs -R "dump /boot/$kernel $build/linux" "$filesystem"
debugfs -R "dump /boot/initrd.img-${kernel#vmlinuz-} $build/initrd" "$filesystem"
[[ -s "$build/linux" && -s "$build/initrd" ]]
rm -- "$raw"
trap - EXIT
qemu-img create -f qcow2 -F qcow2 -b "$platform" "$build/refresh.qcow2"
if [[ ${NEINOS_SPRINT3_BUILD:-0} == 1 ]]; then
    qemu-img resize "$build/refresh.qcow2" 16G
fi

NEINOS_DELTA_REFRESH_KERNEL="$build/linux" NEINOS_DELTA_REFRESH_INITRD="$build/initrd" \
    "$root/run-delta-arm64-vm.sh" "$build/refresh.qcow2" "$build/guest" "$build/seed.iso" &
vm=$!
trap 'kill "$vm" 2>/dev/null || :' EXIT
python3 "$root/refresh-delta-console.py" "$build/guest/tty.sock"
wait "$vm"
grep -a -q '^DELTA_RUNTIME_STAGE_PASS' "$build/guest/serial.log"
trap - EXIT
if [[ $compact_build == 1 ]]; then
    rm -- "$build/seed.iso"
fi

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
