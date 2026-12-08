# neinOS Core

Core exposes a Tokio Unix-socket service and a registry that validates arguments
before calling typed, registered handlers. The standalone daemon exposes
`system.ping`, `system.health`, `capability.list`, `capability.describe` and
`events.query`. The integrated daemon registers additional handlers against the
same library.

## Build and exercise

```sh
cargo build --locked
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings

# In a normal Linux user session, open two terminals.
target/debug/neinosd
# In the second terminal:
target/debug/neinosctl system.ping
target/debug/neinosctl system.health
target/debug/neinosctl capability.list
target/debug/neinosctl capability.describe '{"method":"system.ping"}'
target/debug/neinosctl events.query '{"after":0,"limit":8,"wait_ms":500}'
```

Outside a regular desktop session, set `XDG_RUNTIME_DIR` to an absolute, private
directory owned by the testing user with mode 0700. The daemon creates the
`neinos` subdirectory and `core.sock`, requires same-UID peers, and checks runtime
directory and socket ownership before recovering a stale socket.

The IPC endpoint handles one newline-terminated request per connection. It
bounds frame size to 64 KiB and limits active connections to 32. I/O waits are
limited to five seconds and handler futures to 60 seconds. A handler that
launches separate work owns that work's durability and cancellation behavior.
The socket authenticates the desktop account. Keep it outside worker and plugin
sandboxes and assign their identities through a server-owned broker.

## Registering system operations

Derive `serde::Deserialize` for the argument type and apply
`#[serde(deny_unknown_fields)]`. Use `Registry::register_described` with a
`CapabilityDescriptor` to supply a stable method identifier, numeric capability
version, JSON Schema objects for parameters and results, and permissions.
An identifier is the wire method and its version evolves separately from the
v1 envelope. The input schema describes the Rust parameter type. Validate value
ranges and apply daemon-owned policy for every dispatch. Schema metadata is
documentation. Rust deserialization and the handler enforce actual inputs.

`capability.list` retains its v1 `{methods}` shape. Use
`capability.describe {"method":"…"}` for the canonical descriptor, explicit
aliases and audit policy. `Registry::register_alias` binds a compatibility
name to a canonical method and uses the same handler and policy. Legacy
`Registry::register` handlers remain callable and return `schema_unavailable`
from description requests until their owner adds a descriptor. Unknown methods
return `method_unavailable` and cannot acquire a discoverable schema.

Handlers return `Result<serde_json::Value, RpcError>`. Create a registry clone
with a limited subset of handlers before wiring workflow methods. Registry
clones share handler implementations and a bounded audit log. Enforce each
workflow's allowed methods through its broker before dispatch.

## Health and events

`system.health {}` reports local Core readiness, protocol version, canonical
capability count and event counters. It does not probe model providers or
subsystem readiness.

`events.query` accepts optional `after` (exclusive sequence cursor, default 0),
`limit` (1–64, default 32) and `wait_ms` (0–5000, default 0). At most four waits
can be outstanding. A full subscriber pool returns `event_wait_busy`. A timeout
returns a page, which may be empty. Use `next_after` for the subsequent page and
`latest` to inspect the stream head. `missed` indicates that the log evicted
events before the first returned sequence. The stream retains 256 events in
memory and resets on process restart. A cursor ahead of the stream reports
`cursor_ahead` and returns the current head in `next_after`; clients should clear
their cursor when reconnecting to a new daemon.

The log records canonical topics and a completion outcome for actual dispatches
except health checks and event queries. It excludes request payloads, result
payloads, request IDs, provider details and credentials. Only trusted Rust code
can add fixed lifecycle topics through `registry.events().publish("agent.completed")`.
