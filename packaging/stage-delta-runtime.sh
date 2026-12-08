#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
    echo "Usage: $0 ARM64_BINARY_DIRECTORY NEW_STAGE_DIRECTORY" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
binaries=$(realpath -e -- "$1")
stage=$(realpath -m -- "$2")
mkdir -- "$stage"

for program in neinosd neinosctl; do
    LC_ALL=C readelf -h "$binaries/$program" |
        awk '/Machine:/ { found = $2 == "AArch64" } END { exit !found }'
    install -Dm755 "$binaries/$program" "$stage/usr/bin/$program"
done
DESTDIR="$stage" PREFIX=/usr "$root/components/liquid/install.sh"
unit="$stage/usr/lib/systemd/user/neinosd.service"
install -d "$(dirname -- "$unit")"
sed 's|^ExecStart=%h/.local/bin/neinosd$|ExecStart=/usr/bin/neinosd|' \
    "$root/packaging/neinosd.service" > "$unit"
chmod 0644 "$unit"
install -Dm644 "$root/LICENSE" "$stage/usr/share/doc/neinos/LICENSE"
install -Dm644 "$root/licenses/README.md" "$stage/usr/share/doc/neinos/LICENSES.md"
install -Dm644 "$root/licenses/DAEMON-NOTICES.txt" "$stage/usr/share/doc/neinos/DAEMON-NOTICES.txt"
rust_docs=$(rustc --print sysroot)/share/doc/rust
install -Dm644 "$rust_docs/COPYRIGHT-library.html" "$stage/usr/share/doc/neinos/rust/COPYRIGHT-library.html"
cp -R "$rust_docs/licenses" "$stage/usr/share/doc/neinos/rust/"
if [[ ${NEINOS_STAGE_TESTS:-0} == 1 ]]; then
    qa="$stage/usr/share/neinos/qa"
    install -Dm644 "$root/integration/smoke.py" "$qa/smoke.py"
    install -Dm644 "$root/integration/phase2_smoke.py" "$qa/phase2_smoke.py"
    install -Dm644 "$root/benchmarks/genesis.py" "$qa/benchmark.py"
    install -Dm644 "$root/components/fabric/examples/normalize-whitespace.json" "$qa/normalize-whitespace.json"
fi
