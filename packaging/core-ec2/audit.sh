#!/bin/bash
set -euo pipefail
work="$RUNNER_TEMP/core"
image="$work/$CORE_IMAGE"
out="$work/evidence"
(cd "$work" && sha256sum --strict -c "$CORE_IMAGE.sha256" && cp "$CORE_IMAGE.sha256" "$out/")
qemu-img check -f qcow2 "$image" | tee "$out/qemu-img-check.txt"
qemu-img info --output=json -f qcow2 "$image" | tee "$out/image-info.json"
jq -e '.format == "qcow2" and ."backing-filename" == null and ."virtual-size" == 17179869184' "$out/image-info.json" >/dev/null
stat -c '%s' "$image" > "$out/bytes"
test "$(cat "$out/bytes")" -lt 2000000000
mkdir "$work/root"
# Attach only a temporary read-only partition map of this sealed, verified disk.
qemu-img convert -f qcow2 -O raw -S 4096 "$image" "$work/audit.raw"
dev=$(losetup --find --show --read-only --partscan "$work/audit.raw")
cleanup() {
    if mountpoint -q "$work/root"; then umount "$work/root"; fi
    losetup --detach "$dev"
    rm -f -- "$work/audit.raw"
}
trap cleanup EXIT
udevadm settle --timeout=20
mapfile -t roots < <(lsblk -lnpo NAME,PARTTYPE "$dev" | awk 'tolower($2)=="b921b045-1df0-41c3-af44-4c6f280d3fae"{print $1}')
[[ ${#roots[@]} == 1 && $(blockdev --getro "$dev") == 1 ]]
mount -t ext4 -o ro,noload,nosuid,nodev,noexec "${roots[0]}" "$work/root"
kern="$work/root/usr/share/neinos-kern"
cp "$kern/release.json" "$kern/wayfire-materials.json" "$out/"
jq -e --arg src "$FROZEN_SOURCE" '.edition=="core" and .model_id=="" and .source_commit==$src and .synthesis_profile=="adaptive"' "$out/release.json"
# Inspect the entire installed ext4 root, including inherited files outside KERN's own model folder.
find "$work/root" -xdev -iname '*.gguf' -print > "$out/gguf-files.txt"
[[ ! -s $out/gguf-files.txt ]]
readelf -h "$work/root/usr/lib/neinos/llama/llama-server" | tee "$out/runtime-elf.txt"
grep -q 'Machine:.*AArch64' "$out/runtime-elf.txt"
for path in models.py model_runner.py ui/launch.py store.py vektor.py observation_closure.py maintenance.py; do
    cmp "source/components/kern/$path" "$kern/$path"
    (cd "$kern" && sha256sum "$path") >> "$out/installed-source.sha256"
done
grep -a 'KERN_INSTALLED_FILES {' "$work/build/guest/serial.log" | sed -E 's/^.*KERN_INSTALLED_FILES //' | tr -d '\r' | jq . > "$out/installer-audit.json"
jq -e --arg src "$FROZEN_SOURCE" '.release.edition=="core" and .release.source_commit==$src and (.files|length)>=5' "$out/installer-audit.json"
grep -a '^DELTA_RUNTIME_STAGE_PASS' "$work/build/guest/serial.log" >/dev/null
printf 'Entire root contained zero *.gguf paths. The verified model manager and AArch64 runtime are installed.\n' > "$out/model-inventory.txt"
