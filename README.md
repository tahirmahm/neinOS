# neinOS 0.4 KERN

Sprint IV builds on the verified Sprint III checkpoint. Searchlight uses a local model to generate typed, executable Objectives. Their native controls and saved calculations remain available after inference is disabled.

**EC2 is an internal ARM64 engineering candidate for physical M1 testing.** Complete includes Qwen3.5 2B Q4_K_M and starts synthesis on demand. Core includes the graphical model manager and ships without model weights. [Download Complete](https://github.com/tahirmahm/neinOS/tree/kern-ec2-download/downloads/EC2) · [Download Core](https://github.com/tahirmahm/neinOS/tree/kern-core-ec2-download/downloads/Core-EC2) · [UTM setup and checksums](docs/kern/utm-internal-candidate.md)

The engineering handover records exact image hashes, measured results, open gates and recovery commands. [Sprint IV handover](docs/kern/continuation.md) · [Acceptance ledger](evidence/sprint4/gates.md) · [Architecture](docs/kern/architecture.md) · [EC1 comparison image](https://github.com/tahirmahm/neinOS/tree/kern-ec1-download/downloads/EC1)

## Sprint III checkpoint

Sprint III closes at the engineering checkpoint on `sprint3/checkpoint`. It preserves the verified Delta ARM64 foundation, local Intelligence, Workflows, DELTA, persistence and delivery tooling. The founder rejected the visual implementation and PR #12 remains a draft.

- [Engineering handover](docs/sprint3-handover.md)
- [Start using Sprint III](docs/using-sprint3.md)
- [ARM64 build and UTM setup](components/foundation/SPRINT_III.md)
- [Design system](DESIGN_SYSTEM.md) and [reviewed native design skills](.agents/skills/SOURCE_AUDIT.md)
- [Current status](BUILD_STATUS.md) and [acceptance gates](RELEASE_GATES.md)

## Delta reference

# neinOS 0.2 Delta

Delta is an internal development build of a local-first Linux desktop. It combines
a minimal Debian Wayland session with an optional Rust user runtime. Ordinary
applications and the shell run independently of Core and model providers.

- [Build status and verified evidence](BUILD_STATUS.md)
- [ARM64 image build, UTM trial and guest recovery](components/foundation/DELTA.md)
- [Local RPC v1 and Phase II contracts](contracts/phase2.md)
- [Release gates](RELEASE_GATES.md) and [known limitations](KNOWN_LIMITATIONS.md)
- [Standalone Delta engine and benchmark](components/delta/README.md)
- [Fabric offline plugin and SDK](components/fabric/README.md)
- [Security and reporting](SECURITY.md) and [license notices](licenses/README.md)

The preserved [Genesis baseline](https://github.com/tahirmahm/neinOS/tree/genesis-baseline)
records the earlier Fedora KDE image and its verification limits.

## Build the standalone runtime

On Linux with Rust, a C compiler and Python 3:

```sh
cargo build --manifest-path integration/Cargo.toml --locked --release
python3 integration/smoke.py integration/target/release/neinosd
python3 integration/phase2_smoke.py \
  --plugin components/fabric/examples/normalize-whitespace.json \
  integration/target/release/neinosd
```

The packaged ARM64 builder uses the standard Debian kernel and native labwc plus
Waybar desktop. To stage the release runtime for it, install Zig 0.15.2 and the
Rust `aarch64-unknown-linux-musl` target, then run:

```sh
packaging/build-arm64.sh
NEINOS_STAGE_TESTS=1 packaging/stage-delta-runtime.sh \
  integration/target/aarch64-unknown-linux-musl/release build/delta-stage
```

## Enable optional project execution

Use a private project folder. Treat the runtime and a configured local provider
as trusted parts of the same user's session.

```sh
mkdir -m 700 "$HOME/neinos-project"
mkdir -p "$HOME/.config/neinos"
```

Set `NEINOS_PROJECT_ROOT` and `NEINOS_INDEX_ROOTS` in
`~/.config/neinos/service.env` to the absolute project path. Use regular
files owned by your account. The report broker requires a mode-0700 project
root and rejects group-writable or world-writable sources. For report
generation start your own OpenAI-compatible local server at
`127.0.0.1:11434`, set `NEINOS_INFERENCE_MODE=local` and set `NEINOS_MODEL`
to its model alias. Run `systemctl --user restart neinosd` to load the
configuration. The palette's Reports tab submits an objective and shows the
exact destination and proposed text for approval before creating a new file.
No model weights are part of the default desktop.

For model-dependent Delta nodes, additionally set `NEINOS_MODEL_REVISION` to
the trusted lowercase SHA-256 of the fixed model file. Coordinate model changes
with a daemon restart and a version update. Deterministic Intents need no model.

For optional semantic search, set `NEINOS_EMBED_ADDRESS` to a numeric loopback
endpoint such as `127.0.0.1:11435` and `NEINOS_EMBED_MODEL` to the alias of a
local embedding server. Ordinary FTS search requires no provider.
