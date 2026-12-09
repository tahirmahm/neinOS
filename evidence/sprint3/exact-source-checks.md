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

## Revision 2 rerun

Source `2b7e23c31c6355dd1029aae001ed639847adc4d8`. The rebuilt `neinosd` SHA-256 is `d56b633a7ec0061dec6ed8ae21f1f308fa292d49ba356ebc21a88845b4564025` on x86-64 and `2ce14ca8419467b2af6a9349c6d3c092b5cf633fa6a7fb30f5c38be899bee725` on ARM64. The same locked suite ran 65 Rust tests with zero failures and the same one optional ignored test. Two new virtual-clock checks exercise slow planning and the exact aggregate deadline. The Python suites passed 27 checks. The extra Workflows cases verify understandable guidance for old and revised timeout messages. The IPC smoke suites again passed. All 13 independent authorization regressions passed against the new native binary. [Revision 2 broker results](guard-fixture-candidate-2.json)
