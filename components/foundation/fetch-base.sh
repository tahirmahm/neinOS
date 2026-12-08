#!/usr/bin/env bash
# Fetch the Fedora KDE 44 ARM64 live ISO and verify its pinned Fedora digest.
set -euo pipefail

output_dir=${1:-build}
iso=Fedora-KDE-Desktop-Live-44-1.7.aarch64.iso
digest=61b39df9bb19aff38b7b7c81d7b2a647aa43948b6683c8467091e0edce833a94
url=https://dl.fedoraproject.org/pub/fedora/linux/releases/44/KDE/aarch64/iso

mkdir -p -- "$output_dir"
cd -- "$output_dir"
if [[ ! -e "$iso" ]]; then
    temporary=$(mktemp "./$iso.XXXXXXXX")
    trap 'rm -f -- "$temporary"' EXIT
    curl --fail --location --silent --show-error --retry 2 -o "$temporary" "$url/$iso"
    printf '%s  %s\n' "$digest" "$temporary" | sha256sum --check
    mv -- "$temporary" "$iso"
fi
printf '%s  %s\n' "$digest" "$iso" | sha256sum --check
