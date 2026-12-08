#!/usr/bin/env bash
# Apply a filesystem payload using Fedora dracut's built-in live updates hook.
set -euo pipefail

if [[ $# != 3 ]]; then
    printf 'Usage: %s FEDORA_BASE_ISO STAGED_ROOT NEW_NEINOS_ISO\n' "$0" >&2
    exit 2
fi
base=$(realpath -e -- "$1")
stage=$(realpath -e -- "$2")
output=$(realpath -m -- "$3")
[[ -d "$stage" && ! -e "$output" ]]
printf '%s  %s\n' 61b39df9bb19aff38b7b7c81d7b2a647aa43948b6683c8467091e0edce833a94 "$base" | sha256sum --check
command -v xorriso implantisomd5 >/dev/null

work=$(mktemp -d)
temporary=$(mktemp --tmpdir="$(dirname -- "$output")" .neinos-iso.XXXXXXXX)
trap 'rm -rf -- "$work"; rm -f -- "$temporary"' EXIT
xorriso -osirrox on -indev "$base" -extract /boot/grub2/grub.cfg "$work/original.cfg"
sed -e 's/set default="1"/set default="0"/' \
    -e 's/rd.live.image/rd.live.image rd.live.overlay.overlayfs=1/g' \
    -e 's/Start Fedora-KDE-Desktop-Live/Start neinOS Genesis/g' \
    -e 's/start Fedora-KDE-Desktop-Live/start neinOS Genesis/g' \
    "$work/original.cfg" > "$work/grub.cfg"

# Preserve the original media label and EFI partition. Use a fixed El Torito
# timestamp, normalize payload timestamps in a temporary stage, and use root UID/GID.
epoch=${SOURCE_DATE_EPOCH:-1777046400}
date_stamp=$(date --utc --date="@$epoch" +%Y%m%d%H%M%S00)
cp -a -- "$stage" "$work/stage"
find "$work/stage" -type d -exec chmod 0755 -- {} +
find "$work/stage" -exec touch -h -d "@$epoch" -- {} +
touch -d "@$epoch" "$work/grub.cfg"
xorriso -indev "$base" -outdev "$temporary" \
    -boot_image any replay -boot_image any gpt_disk_guid=volume_date_uuid \
    -volume_date all_file_dates "$date_stamp" \
    -volume_date uuid "$date_stamp" -uid 0 -gid 0 \
    -map "$work/grub.cfg" /boot/grub2/grub.cfg \
    -map "$work/stage" /updates -commit -end
implantisomd5 --force --supported-iso "$temporary"
mv -nT -- "$temporary" "$output"
if [[ -e "$temporary" ]]; then
    printf 'Output already exists: %s\n' "$output" >&2
    exit 1
fi
(
    cd -- "$(dirname -- "$output")"
    sha256sum -- "$(basename -- "$output")" > "$(basename -- "$output").sha256"
)
