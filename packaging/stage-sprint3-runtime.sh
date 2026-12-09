#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
    printf 'Usage: %s ARM64_BINARIES NEW_STAGE_DIRECTORY PINNED_LLAMA_ARCHIVE\n' "$0" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
archive=$(realpath -e -- "$3")
expected=004a211a19f9e842c9c261759a8925417aa65024578f1adc6d5d6196f6399e96
printf '%s  %s\n' "$expected" "$archive" | sha256sum --check
"$root/packaging/stage-delta-runtime.sh" "$1" "$2"
stage=$(realpath -e -- "$2")
revision=$(git -C "$root" rev-parse HEAD)
printf '{"name":"neinOS","version":"0.3.0-dev","source_commit":"%s"}\n' "$revision" \
    > "$stage/usr/share/neinos-sprint3/release.json"
tmp=$(mktemp -d --tmpdir="$(dirname -- "$stage")" llama-stage.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
tar --extract --gzip --no-same-owner --file "$archive" --directory "$tmp"
source_dir="$tmp/llama-b13077"
lib_dir="$stage/usr/lib/neinos/llama"
LC_ALL=C readelf -h "$source_dir/llama-server" | awk '/Machine:/ { ok = $2 == "AArch64" } END { exit !ok }'
install -Dm755 "$source_dir/llama-server" "$lib_dir/llama-server"
cp -a -- "$source_dir"/libllama-server-impl.so "$source_dir"/libllama-common.so* \
    "$source_dir"/libllama.so* "$source_dir"/libmtmd.so* "$source_dir"/libggml.so* \
    "$source_dir"/libggml-base.so* "$source_dir"/libggml-cpu-*.so "$lib_dir/"
test -z "$(find "$lib_dir" -xtype l -print -quit)"
install -Dm644 "$source_dir/LICENSE" "$stage/usr/share/doc/neinos/llama.cpp-LICENSE"
cat > "$stage/usr/share/doc/neinos/llama.cpp-SOURCE" <<SOURCE
llama.cpp b13077, CPU Linux ARM64 distribution
https://github.com/ggml-org/llama.cpp/tree/b13077
https://github.com/ggml-org/llama.cpp/releases/download/b13077/llama-b13077-bin-ubuntu-arm64.tar.gz
Vendor archive SHA-256 $expected
The model is installed separately from the native Models panel.
SOURCE
