# Sprint III source verification

Runtime source `efd2b2a13476bf7b52194e33d78fa413c1290c67`. Rust 1.100.1, LLVM 23.1.5 and the locked dependency graph built native x86-64 and static ARM64 runtimes. The ARM64 build used Zig 0.15.2 through the existing musl build script. The SHA-256 of `neinosd` is `26b91555bbbca2a120c1beab7812d9c709fae687b3d883d131aa2c9a1c66ce1d` for x86-64 and `70d0ad3afcf17f8caa0cb17e40beef522d9362fecd913ec81ac3af6651338454` for ARM64.

| Locked Rust package | Passed | Failed | Ignored |
| --- | ---: | ---: | ---: |
| Core | 9 | 0 | 0 |
| Delta | 6 | 0 | 0 |
| Fabric | 5 | 0 | 0 |
| Guard | 8 | 0 | 0 |
| Hands | 11 | 0 | 0 |
| Memory | 7 | 0 | 1 |
| Mind | 5 | 0 | 0 |
| Swarm | 12 | 0 | 0 |
| Total | 63 | 0 | 1 |

Rust tests used `cargo test --manifest-path components/<package>/Cargo.toml --locked --offline`. The ignored Memory case needs an explicit embedding provider. The integration manifest also built in test mode and contains zero direct Rust tests. Installed-image journeys and broker IPC use separate harnesses.

| Python suite | Passed | Failed |
| --- | ---: | ---: |
| Model setup | 5 | 0 |
| Settings services | 10 | 0 |
| Saved report readiness | 3 | 0 |
| Compositor material probe | 3 | 0 |
| Software inventory | 4 | 0 |
| Total | 25 | 0 |

The separate-process authorization fixture passed 13 checks against the native binary. It used a scripted loopback planner for reproducible denial, revocation and cancellation behavior. The process trust boundary is documented separately. [Fixture results](guard-fixture-after-revocation-fix.json) · [Scope restart verification](project-scope-retest.json) · [Security](../../SECURITY.md)

The Core IPC smoke passed with the native runtime and with the static ARM64 runtime under QEMU user emulation. Both verified socket permissions, ping, registry, denial, FTS5, workflow execution, replay after restart and project revocation. An additional native Delta IPC smoke verified index updates, selective repair, full-recomputation digest equivalence, stale denial, explicit plugin lifecycle and persistent Intent history. These suites report behavior through the actual daemon socket.
