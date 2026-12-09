#!/usr/bin/env bash
# Fetch the exact dependency closure pinned from the signed Debian snapshot.
set -euo pipefail

if [[ $# != 1 ]]; then
    printf 'Usage: %s STAGE_PACKAGES_DIRECTORY\n' "$0" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
snapshot=https://snapshot.debian.org/archive/debian/20261208T155000Z
mkdir -p -- "$1"
destination=$(realpath -e -- "$1")
umask 022
drops=$(mktemp -d --tmpdir="$destination" .download.XXXXXXXX)
trap 'rm -rf -- "$drops"' EXIT
while read -r digest poolpath; do
    filename=${poolpath##*/}
    [[ "$digest" =~ ^[a-f0-9]{64}$ && "$filename" =~ ^[A-Za-z0-9+_.~-]+\.deb$ ]]
    [[ "$poolpath" =~ ^pool/main/[^/]+/[^/]+/[^/]+\.deb$ ]]
    if [[ -f "$destination/$filename" ]] &&
        printf '%s  %s\n' "$digest" "$destination/$filename" | sha256sum --check --status; then
        continue
    fi
    curl --fail --location --silent --show-error --retry 2 --max-time 120 \
        --output "$drops/$filename" "$snapshot/$poolpath"
    printf '%s  %s\n' "$digest" "$drops/$filename" | sha256sum --check
    mv -T -- "$drops/$filename" "$destination/$filename"
done < "$root/sprint3-packages.sha256"
