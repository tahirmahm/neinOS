#!/usr/bin/env bash
# The sealed Sprint III donor already contains the pinned OS and ARM64 runtime.
set -euo pipefail
if [[ $# != 4 ]]; then
    echo 'Usage: build-kern-arm64.sh SEALED_SPRINT3_QCOW2 KERN_STAGE NEW_OUTPUT_QCOW2 NEW_BUILD_DIRECTORY' >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "$0")" && pwd)
base=$(realpath -e -- "$1")
stage=$(realpath -e -- "$2")
printf '%s  %s\n' 9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9 "$base" | sha256sum --check
[[ -s "$stage/usr/share/neinos-kern/release.json" && -x "$stage/usr/bin/neinos-searchlight" ]]
export NEINOS_KERN_BUILD=1
exec "$root/refresh-delta-arm64.sh" "$base" "$stage" "$3" "$4"
