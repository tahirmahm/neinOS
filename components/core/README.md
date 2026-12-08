# neinOS Core

Core exposes a Tokio Unix-socket service and a registry that validates arguments
before calling typed, registered handlers. The standalone daemon exposes
`system.ping` and `capability.list`. The integrated daemon registers additional
handlers against the same library.

## Build and exercise

```sh
cargo build --locked
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings

# In a normal Linux user session, open two terminals.
target/debug/neinosd
# In the second terminal:
target/debug/neinosctl system.ping
target/debug/neinosctl capability.list
```

Outside a regular desktop session, set `XDG_RUNTIME_DIR` to an absolute, private
directory owned by the testing user with mode 0700. The daemon creates the
`neinos` subdirectory and `core.sock`, requires same-UID peers, and checks runtime
directory and socket ownership before recovering a stale socket.

The IPC endpoint handles one newline-terminated request per connection. It
bounds frame size to 64 KiB and limits active connections to 32. I/O waits are
limited to five seconds and handler futures to 60 seconds. A handler that
launches separate work owns that work's durability and cancellation behavior.

## Registering system operations

Derive `serde::Deserialize` for the argument type and apply
`#[serde(deny_unknown_fields)]`. Then use
`registry.register::<YourParams, _, _>("example.operation", handler)`.
Handlers return `Result<serde_json::Value, RpcError>`. Validate value ranges in
the handler and apply daemon-owned policy for every dispatch. Create a registry
clone containing only authorized deterministic handlers before wiring workflow
methods if replay must run against a limited registry. Registry clones share
the same handler implementations.
