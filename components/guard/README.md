# Guard

Call `authorize` at each daemon dispatch boundary. Supply `Origin::LocalUser`
after Core authenticates the same-user IPC peer. Supply `Origin::Workflow` for
each scheduler step, including steps recovered from persistent storage, and
`Origin::Model` if a model result reaches an authorization boundary.

Local clients can request the IPC methods declared in protocol v1. Workflow
steps can request ping and scoped search. Models have no capability authority.
Capability arguments still require typed validation, and each handler enforces
the configured filesystem or application scope.

The same-user IPC principal includes local processes running under that UID.
It provides no attestation of human presence or approval. Keep operations
requiring either outside the available capability set.

```sh
cargo fmt --check
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
```
