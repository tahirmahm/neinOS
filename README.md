# neinOS 0.1 Genesis

neinOS is an AI-native desktop built on Fedora KDE. The Genesis development
branch integrates a native palette with a per-user daemon for search, workflows
and optional inference. Check [build status](BUILD_STATUS.md) for verified features
and outstanding release gates.

## Build and exercise the daemon

On Linux, install stable Rust, a C compiler and Python 3. From an integrated
checkout run:

```sh
cargo build --manifest-path integration/Cargo.toml --locked
python3 integration/smoke.py integration/target/debug/neinosd
```

Install the user daemon with `packaging/install-user.sh --enable`. It starts with
the KDE graphical session. To authorize
file indexing, create `~/.config/neinos/service.env` and set
`NEINOS_INDEX_ROOTS` to an explicit colon-separated list of absolute paths.
Restart the user service to apply changes and rebuild the index. Leave the
variable unset for an empty index. See the Mind component for inference setup.

[Architecture and release gates](ARCHITECTURE.md) · [IPC protocol](contracts/protocol.md)

Original source code and documentation use the MIT license. Built images and
dependency bundles also include upstream components with their own licenses.

The user installer also stages the Qt palette. Install PySide6 (including Qt
Quick and SVG support) before launching `~/.local/bin/neinos-liquid`. On KDE,
use the installed application entry for the palette.

## Build ARM64 live media

Install Zig 0.15.2 and add the Rust `aarch64-unknown-linux-musl` target with
`rustup target add aarch64-unknown-linux-musl`. Run
`packaging/build-arm64.sh`, then use binaries from
`integration/target/aarch64-unknown-linux-musl/release` in the
[Foundation build](components/foundation/README.md).

`packaging/package-runtime.sh` creates an architecture-checked runtime archive
and SHA-256 file from already-built binaries. The runtime archive installs on an
existing Linux desktop. The live ISO boots a disposable ARM64 system.
