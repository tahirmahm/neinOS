#!/usr/bin/env bash
# Resolve the required ARM64 packages against the pinned Debian base and signed snapshot.
set -euo pipefail

if [[ $# != 2 ]]; then
    printf 'Usage: %s VERIFIED_BASE_QCOW2 NEW_CACHE_DIRECTORY\n' "$0" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
base=$(realpath -e -- "$1")
digest=0a988a8c6374247b5abc5e960978ad9490e4132b1b8d2668f8b05db09f03bf7316c8df4d93125ac19f99085fd80e096f964a94e638d1738d999620b39e499e58
printf '%s  %s\n' "$digest" "$base" | sha512sum --check

mkdir -m 755 -- "$2"
cache=$(realpath -e -- "$2")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
apt_dir="$work/apt"
mkdir -p "$apt_dir"/{lists,cache/archives}/partial
printf '%s\n' \
    'deb [arch=arm64 check-valid-until=no signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://snapshot.debian.org/archive/debian/20261208T155000Z/ trixie main' \
    'deb [arch=arm64 check-valid-until=no signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://snapshot.debian.org/archive/debian-security/20261208T155000Z/ trixie-security main' \
    > "$apt_dir/sources.list"

# The digest-pinned base has an ext4 root beginning at LBA 262144 (128 MiB).
# Read its package status without mounting it or executing anything in it.
qemu-img convert -O raw "$base" "$work/base.raw"
dd if="$work/base.raw" of="$work/root.raw" bs=1M skip=128 conv=sparse status=none
debugfs -R 'cat /var/lib/dpkg/status' "$work/root.raw" > "$work/status"
grep -q '^Package: linux-image-cloud-arm64$' "$work/status"
cat > "$apt_dir/apt.conf" <<APT
APT::Architecture "arm64";
APT::Architectures { "arm64"; };
Dir::Etc::sourcelist "$apt_dir/sources.list";
Dir::Etc::sourceparts "$apt_dir/unused";
Dir::Etc::parts "$apt_dir/unused";
Dir::State::status "$work/status";
Dir::State::lists "$apt_dir/lists";
Dir::Cache "$apt_dir/cache";
Acquire::Retries "2";
APT
mkdir "$apt_dir/unused"
export APT_CONFIG="$apt_dir/apt.conf"
mapfile -t packages < "$root/delta-packages.txt"
apt-get update
apt-get --print-uris --yes --no-install-recommends install "${packages[@]}" > "$work/plan"
python3 "$root/cache-delta-debs.py" "$work/plan" "$apt_dir/lists" "$cache"
(
    cd -- "$cache"
    sha256sum -- *.deb > SHA256SUMS
)
