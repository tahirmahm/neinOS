# neinOS Fabric

Fabric runs offline document plugins from declarative JSON manifests. The
manifest selects one of two statically compiled operations. It cannot provide
code, executable paths, imports, callbacks or plugin-defined tools.

- `normalize_whitespace` replaces runs of Unicode whitespace with one space
  and removes leading and trailing whitespace.
- `word_count` reports whitespace-separated words, LF or CRLF-delimited lines
  and UTF-8 bytes.

The operator explicitly supplies all text. Operations have no filesystem,
network, environment, credential, subprocess or daemon-socket access.
Catalog management uses SQLite outside the document transform. The caller
must authorize management and invocation before calling the Rust library.

## Build and run the reference plugin

Run from the repository root with Rust and a C compiler installed:

```sh
cargo build --manifest-path components/fabric/Cargo.toml --locked
scratch=$(mktemp -d)
catalog="$scratch/plugins.db"
fabric="$PWD/components/fabric/target/debug/neinos-fabric"
plugin=org.neinos.normalize-whitespace

"$fabric" "$catalog" install < components/fabric/examples/normalize-whitespace.json
"$fabric" "$catalog" activate "$plugin"
printf '  The   project\n  notes.  \n' | "$fabric" "$catalog" invoke "$plugin"
"$fabric" "$catalog" list
"$fabric" "$catalog" untrust "$plugin"
"$fabric" "$catalog" inspect "$plugin"
"$fabric" "$catalog" remove "$plugin"
```

The example invocation returns:

```json
{"id":"org.neinos.normalize-whitespace","output":{"kind":"text","text":"The project notes."},"version":"1.0.0"}
```

The CLI opens a catalog in an existing private directory. Use a user-owned
directory with mode 0700. The CLI works directly as the operating system
account that owns the catalog. Integrated clients should use the daemon
broker so management and invocation follow the same authority and audit
checks as other system methods.

## Manifests and lifecycle

A [JSON Schema](manifest.schema.json) describes v1 manifests. The runtime
checks the 4 KiB manifest length, exact API compatibility, reverse-domain
identifier, numeric major/minor/patch version, role, operation and manual
lifecycle. Some limits, including UTF-8 bytes, are tighter than JSON Schema's
character limits. The `publisher` and `provenance` fields are operator-supplied
labels. They carry no signature, verification or download authority.

The only accepted capability is `caller_text`. Dependencies, filesystem
scopes, network scopes and credentials must be empty. Input and output budgets
apply to each call and cannot exceed 8192 bytes. The budget counts UTF-8 text
bytes for normalization and JSON bytes for the statistics object. The catalog
holds at most 32 plugins. It stores manifests and lifecycle state, with no
invoked text or results.

| Operation | State change |
| --- | --- |
| Install | Creates an inactive plugin. |
| Activate | Enables an inactive plugin. |
| Suspend | Disables an active plugin until explicit activation. |
| Update | Replaces the manifest for the same ID and claimed publisher at a higher version, then leaves it inactive. |
| Untrust | Records a revocation that also blocks activation and updates. |
| Remove | Deletes the entry. A future install starts inactive. |

Catalog transactions order invocations with revocation across processes.
A call already ordered before revocation can finish. No invocation can
begin under the revoked catalog state.

## Local SDKs

Rust callers can open a `neinos_fabric::Catalog` and use the typed `Manifest`,
`PluginSummary` and `Invocation` types. Catalog operations provide
`Error::code()` for structured errors. The daemon owns the authority of each
call and should audit lifecycle actions without persisting manifests or text
in dispatch events.

The dependency-free Python client implements Core v1 framing, response
matching and same-UID socket checking. Use it from a trusted local Linux
client. This library does not make the socket suitable for workers, plugins
or remote clients.

```sh
PYTHONPATH=components/fabric/python python3 - <<'PY'
from neinos_ipc import call

print(call("system.health", {}))
methods = call("capability.list", {})["methods"]
if "plugins.list" in methods:
    print(call("capability.describe", {"method": "plugins.list"}))
    print(call("plugins.list", {}))
PY
```

The native [Plugin Manager](../liquid/plugins/README.md) reviews and
installs local Fabric manifests, manages their permission and runs the
two compiled document operations. Its client is inside the trusted desktop
UID. Fabric accepts text and activation state through the existing broker.
Executable plugins, external connectors, remote authentication and MCP
transport remain disabled.

## Verification

```sh
cargo fmt --manifest-path components/fabric/Cargo.toml --check
cargo test --manifest-path components/fabric/Cargo.toml --locked
cargo clippy --manifest-path components/fabric/Cargo.toml --locked --all-targets -- -D warnings
```
