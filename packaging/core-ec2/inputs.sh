#!/bin/bash
set -euo pipefail
work="$RUNNER_TEMP/core"
mkdir -p "$work/evidence" "$work/lfs"
git -C "$work/lfs" init -q
git -C "$work/lfs" remote add origin https://github.com/tahirmahm/neinOS.git
git -C "$work/lfs" config credential.https://github.com.helper '!gh auth git-credential'
restore() {
    local sha=$1 size=$2 name=$3
    printf 'version https://git-lfs.github.com/spec/v1\noid sha256:%s\nsize %s\n' "$sha" "$size" |
        env -u GIT_LFS_SKIP_SMUDGE git -C "$work/lfs" lfs smudge -- "$name" > "$work/$name"
    test "$(stat -c '%s' "$work/$name")" = "$size"
    printf '%s  %s\n' "$sha" "$work/$name" | sha256sum --strict -c -
}
restore 9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9 972488704 donor.qcow2
restore a47eb3a0cbd1e4c9a73fbda5c41040a217747c5405491bc06ea89248a7213066 1966860 KERN-EC1-build-inputs.tar.gz
tar --no-same-owner -xzf "$work/KERN-EC1-build-inputs.tar.gz" -C "$work"
(cd "$work/ec1-build-inputs" && sha256sum --strict -c SHA256SUMS)
while read -r sha pool; do
    name=${pool##*/}
    target="$work/ec1-build-inputs/archives/$name"
    if [[ ! -f $target ]]; then
        snapshot=$(awk -v filename="$name" '$2==filename{print $1}' builder/packaging/core-ec2/snapshot-identifiers)
        [[ $snapshot =~ ^[0-9a-f]{40}$ ]]
        if ! curl --proto '=https' --proto-redir '=https' -fLsS --retry 2 -o "$target" "https://deb.debian.org/debian/$pool"; then
            curl --proto '=https' --proto-redir '=https' -fLsS --retry 3 -o "$target" "https://snapshot.debian.org/file/$snapshot"
        fi
    fi
    printf '%s  %s\n' "$sha" "$target" | sha256sum --strict -c -
done < source/components/liquid/materials/wayfire/arm64-packages.sha256
