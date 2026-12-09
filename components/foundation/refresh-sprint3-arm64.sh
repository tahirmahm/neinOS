#!/usr/bin/env bash
# Compose Sprint III over the exact distributed Delta V5 disk.
set -euo pipefail

if [[ $# != 4 ]]; then
    printf 'Usage: %s SEALED_DELTA_V5 STAGED_ROOT NEW_OUTPUT_QCOW2 NEW_BUILD_DIRECTORY\n' "$0" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
platform=$(realpath -e -- "$1")
stage=$(realpath -e -- "$2")
printf '%s  %s\n' da1b1757ea0ac4b63e4ab7ae1bc890c260fef26f919548d6e8da528a1625c05e "$platform" | sha256sum --check
[[ -x "$stage/usr/bin/neinos-system" && -x "$stage/usr/lib/neinos/llama/llama-server" ]]
export NEINOS_SPRINT3_BUILD=1
exec "$root/refresh-delta-arm64.sh" "$platform" "$stage" "$3" "$4"
