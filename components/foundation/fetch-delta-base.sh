#!/usr/bin/env bash
set -euo pipefail

output_dir=${1:-build}
base=debian-13-genericcloud-arm64-20261208-2686.qcow2
digest=0a988a8c6374247b5abc5e960978ad9490e4132b1b8d2668f8b05db09f03bf7316c8df4d93125ac19f99085fd80e096f964a94e638d1738d999620b39e499e58
mkdir -p -- "$output_dir"
cd -- "$output_dir"
if [[ ! -e "$base" ]]; then
    temporary=$(mktemp "./$base.XXXXXXXX")
    trap 'rm -f -- "$temporary"' EXIT
    curl --fail --location --silent --show-error --retry 2 -o "$temporary" \
        "https://cloud.debian.org/images/cloud/trixie/20261208-2686/$base"
    printf '%s  %s\n' "$digest" "$temporary" | sha512sum --check
    mv -- "$temporary" "$base"
fi
printf '%s  %s\n' "$digest" "$base" | sha512sum --check
