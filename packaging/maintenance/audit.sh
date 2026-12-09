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
if [[ $EDITION == core ]]; then test "$(cat "$out/bytes")" -lt 2000000000; fi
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
model_id=""
if [[ $EDITION == complete ]]; then model_id=qwen3.5-2b; fi
jq -e --arg src "$FROZEN_SOURCE" --arg edition "$EDITION" --arg model "$model_id" \
  '.edition==$edition and .model_id==$model and .source_commit==$src and .synthesis_profile=="adaptive" and .base_sha256=="9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9"' "$out/release.json"
# Inspect the entire installed ext4 root, including inherited files outside KERN's own model folder.
find "$work/root" -xdev -iname '*.gguf' -print > "$out/gguf-files.txt"
if [[ $EDITION == core ]]; then
    [[ ! -s $out/gguf-files.txt ]]
else
    model="$kern/models/Qwen3.5-2B-Q4_K_M.gguf"
    [[ $(cat "$out/gguf-files.txt") == "$model" && $(stat -c '%s' "$model") == 1280835840 ]]
    printf '%s  %s\n' aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223 "$model" | sha256sum --strict -c -
fi
stage="$work/stage"
while IFS= read -r -d '' path; do
    rel=${path#"$stage/"}
    cmp "$path" "$work/root/$rel"
    (cd "$work/root" && sha256sum "$rel") >> "$out/settings-installed.sha256"
done < <(find "$stage/usr/share/neinos-sprint3/settings" -type f -print0)
test -s "$out/settings-installed.sha256"
readelf -h "$work/root/usr/lib/neinos/llama/llama-server" | tee "$out/runtime-elf.txt"
grep -q 'Machine:.*AArch64' "$out/runtime-elf.txt"
for path in models.py model_runner.py ui/launch.py store.py vektor.py observation_closure.py maintenance.py; do
    cmp "source/components/kern/$path" "$kern/$path"
    (cd "$kern" && sha256sum "$path") >> "$out/installed-source.sha256"
done
grep -a 'KERN_INSTALLED_FILES {' "$work/build/guest/serial.log" | sed -E 's/^.*KERN_INSTALLED_FILES //' | tr -d '\r' | jq . > "$out/installer-audit.json"
jq -e --arg src "$FROZEN_SOURCE" --arg edition "$EDITION" '.release.edition==$edition and .release.source_commit==$src and (.files|length)>=5' "$out/installer-audit.json"
grep -a '^DELTA_RUNTIME_STAGE_PASS' "$work/build/guest/serial.log" >/dev/null
