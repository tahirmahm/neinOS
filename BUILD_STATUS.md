# Genesis build status

Official repository cloned. Remote had zero refs. Shared protocol v1 and nine
release acceptance gates established. No implementation tests, performance
measurements or guest verification have run as of this baseline.

| Agent | Exclusive directory | Assignment | Evidence |
| --- | --- | --- | --- |
| Foundation | components/foundation | Fedora KDE image, packaging and guest boot | In progress |
| Liquid | components/liquid | Qt Quick palette and native branding | In progress |
| Core | components/core | Rust daemon, socket and registry | In progress |
| Mind | components/mind | Local and optional cloud inference | In progress |
| Swarm | components/swarm | Persistent tasks and workflow replay | In progress |
| Memory | components/memory | SQLite FTS5 scoped indexing | In progress |
| Hands | components/hands | Typed native operations | Pending |
| Guard | components/guard | Default-deny policy and defensive tests | Pending |

## Coordinator

- `81c8dab` initialized `main` on the official remote, whose initial ref list was empty.
- `fea0507`, `95ecfb5` and `c39cc18` on `genesis/integration` add the
  service unit, smoke harness, task schema and integration entrypoint.
- All eight specialist worktrees exist in `/workspace/work/neinos`. The current
  session supports six simultaneous specialists. Hands and Guard are queued.
- Host is Debian x86-64 with no `/dev/kvm`. Foundation is preparing software-emulated ARM64 verification.
- Installer shell syntax and smoke harness Python compilation passed.
  Component integration, VM evidence and baseline metrics are pending.
