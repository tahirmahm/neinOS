#!/bin/bash
# Recover only the selected licensed model from the hash-verified public Complete EC2.
set -euo pipefail
work="$RUNNER_TEMP/core"
scratch=$(mktemp -d "$work/weight-readback.XXXXXXXX")
cd "$scratch"
image=neinos-0.4-kern-complete-arm64-ec2.qcow2
digest=aca19c8e9f292f942658536cfbf57bb3c433b8c8fe70417d503623bd217eea59
model=Qwen3.5-2B-Q4_K_M.gguf
weights=aaf42c8b7c3cab2bf3d69c355048d4a0ee9973d48f16c731c0520ee914699223
curl --proto '=https' --proto-redir '=https' -fLsS --retry 3 'https://raw.githubusercontent.com/tahirmahm/neinOS/6a0c8a64a578acb1b639783c25f23b819d1a60ed/downloads/EC2/download-ec2.sh' -o download.sh
echo '103d373c760a9dcb33c827f2295ca62f98d97d4c4411bfeeaf1baeea9e6f3916  download.sh' | sha256sum --strict -c -
sh download.sh
[[ $(stat -c '%s' "$image") == 2239758336 ]]
printf '%s  %s\n' "$digest" "$image" | sha256sum --strict -c -
# The public script retains complete parts. The finished disk has already been checked.
rm -- EC2-download-parts/"$image".part-000{0,1}
qemu-img convert -f qcow2 -O raw -S 4096 "$image" previous.raw
dev=$(sudo losetup --find --show --read-only --partscan previous.raw)
mkdir mnt
cleanup() {
    if mountpoint -q mnt; then sudo umount mnt; fi
    sudo losetup --detach "$dev"
}
trap cleanup EXIT
sudo udevadm settle --timeout=20
mapfile -t roots < <(lsblk -lnpo NAME,PARTTYPE "$dev" | awk 'tolower($2)=="b921b045-1df0-41c3-af44-4c6f280d3fae"{print $1}')
[[ ${#roots[@]} == 1 && $(sudo blockdev --getro "$dev") == 1 ]]
sudo mount -t ext4 -o ro,noload,nosuid,nodev,noexec "${roots[0]}" mnt
p="mnt/usr/share/neinos-kern/models/$model"
test "$(stat -c '%s' "$p")" == 1280835840
cp "$p" "$work/$model"
printf '%s  %s\n' "$weights" "$work/$model" | sha256sum --strict -c -
cleanup
trap - EXIT
rm -- previous.raw "$image"
printf '{"source_image_sha256":"%s","bytes":1280835840,"model_sha256":"%s"}\n' "$digest" "$weights" > "$work/evidence/recovered-model.json"
