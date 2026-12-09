# neinOS architecture

The active Sprint IV design is documented in [KERN architecture](docs/kern/architecture.md). The historical foundations below describe earlier revisions.

Phase II seams and ownership are in [DELTA contracts](contracts/phase2.md).
The active desktop decision is tracked in [the foundation evaluation](docs/adr/0001-desktop-evaluation.md).

## Preserved Genesis baseline

Fedora KDE and KWin Wayland provide an offline desktop. A native Qt Quick palette
calls a Rust user service. systemd owns service lifecycle. Platform dependencies,
packages and VM image construction live in Foundation.

## Dependency graph

- Liquid → Core IPC.
- Core → Guard, Mind, Memory, Hands and Swarm.
- Swarm → typed workflows and the Core dispatcher. Core reauthorizes each step.
- Memory → SQLite FTS5 and explicitly authorized roots.
- Hands → Guard authorization and fixed local operations.
- Foundation → integrated binaries, desktop session and VM smoke tests.

The alpha uses per-user Unix IPC and one trusted local user as the principal.
Models are untrusted and cannot declare permissions or invoke tools directly.
The coordinator integrates independent crates only after their local tests pass.
See [protocol](contracts/protocol.md).

## Release acceptance

1. ARM64 guest boots from packaged media and reaches a usable offline KDE session.
2. Native palette renders in guest and supports file lookup and application launch.
3. Rust daemon works through the real socket and rejects malformed or oversized input.
4. Deterministic requests work offline and explicit local inference returns real output.
5. Tasks persist across restart, honor cancellation, and enforce concurrency limits.
6. Authorized text is indexed and retrieved through FTS5.
7. Approved workflows replay deterministically and recheck permissions on every step.
8. Default-deny, traversal and symlink tests pass. Browser features require verified isolation.
9. Release includes reproducible build instructions, checksums, license notices, guest
   screenshot and end-to-end evidence, with idle RAM, CPU, startup, command latency
   and task timing compared against the same Fedora base.
