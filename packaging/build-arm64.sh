#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
command -v zig >/dev/null
command -v cargo >/dev/null
wrappers=$(mktemp -d)
trap 'rm -rf -- "$wrappers"' EXIT
cat > "$wrappers/cc" <<'WRAPPER'
#!/usr/bin/env bash
arguments=()
for argument in "$@"; do
    if [[ $argument != --target=aarch64-unknown-linux-musl ]]; then
        arguments+=("$argument")
    fi
done
exec zig cc -target aarch64-linux-musl "${arguments[@]}"
WRAPPER
cat > "$wrappers/ar" <<'WRAPPER'
#!/usr/bin/env sh
exec zig ar "$@"
WRAPPER
chmod +x "$wrappers/cc" "$wrappers/ar"
host=$(rustc -vV | sed -n 's/^host: //p')
export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER
CARGO_TARGET_AARCH64_UNKNOWN_LINUX_MUSL_LINKER="$(rustc --print sysroot)/lib/rustlib/$host/bin/rust-lld"
export CC_aarch64_unknown_linux_musl="$wrappers/cc"
export AR_aarch64_unknown_linux_musl="$wrappers/ar"
cargo build --manifest-path "$root/integration/Cargo.toml" --locked --release \
    --target aarch64-unknown-linux-musl --target-dir "$root/integration/target"
