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

## DELTA permission broker

`PermissionBroker` keeps agent and plugin identities, scope grants,
permission epochs and exact write approvals inside the trusted daemon.
A grant covers one server-selected scope. The broker binds an approval to
the subject, scope, relative destination and digest of the bytes being
committed. Approval TTL is capped at five minutes. Each successful consume
invalidates that approval, even if the storage operation later fails.

Obtain a read permit immediately before scoped access. Hold a consumed
write permit until the storage transaction finishes. Permits serialize
policy changes with the corresponding synchronous effects. Avoid awaiting
anything or re-entering the broker while holding a permit. The storage
layer still validates paths, ownership and concurrent file changes.
Scopes should identify immutable, server-owned project roots.

Only trusted same-UID requests may issue, approve, revoke or rotate an
epoch. This is a local process trust boundary. Run components without
trusted daemon access if they cannot share that trust. Keep approvals
and grants out of proposals and IPC response payloads. The in-memory
broker starts fresh on daemon restart.
