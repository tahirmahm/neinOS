#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
prefix="$HOME/.local"
units="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

cargo build --manifest-path "$root/integration/Cargo.toml" --locked --release \
    --target-dir "$root/integration/target"
install -Dm755 "$root/integration/target/release/neinosd" "$prefix/bin/neinosd"
install -Dm755 "$root/integration/target/release/neinosctl" "$prefix/bin/neinosctl"
install -Dm644 "$root/packaging/neinosd.service" "$units/neinosd.service"
PREFIX="$prefix" "$root/components/liquid/install.sh"
if [[ ${1:-} == --enable ]]; then
    systemctl --user daemon-reload
    systemctl --user enable neinosd.service
    if systemctl --user is-active --quiet graphical-session.target; then
        systemctl --user restart neinosd.service
    fi
fi
