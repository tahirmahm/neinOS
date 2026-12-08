# Phase II build status

Starting commit `4cce98d9537f4f42e0090288a2a974ca618a8654` from official `main`.
Genesis is preserved on `genesis-baseline`. Work proceeds on `phase2/integration`.
The founder's M1/UTM usability failures are open P0s. [Phase II release gates](RELEASE_GATES.md).

## Phase II workstream record

| Workstream | Verified commits | Evidence and current boundary |
| --- | --- | --- |
| Foundation | `7fb69db` and follow-ups | Signed persistent Debian ARM64 build pipeline and offline package closure. Packaged cold-boot checks tracked separately. |
| Liquid | `f363e98`, `97251dd`, `9855898` | Native labwc desktop, actual dock/window focus, applications, scaling and Qt report confirmation. Five Qt tests and native x86-64 captures. |
| Core | `3c8608b` | Nine tests and real Unix socket health, descriptors and bounded event queries. Genesis RPC retained. |
| Mind and Swarm | `7157aeb` | Five Mind and twelve Swarm tests. Real Qwen planned two scoped reads and a report. Fully unrestricted agents and online research remain out of scope. |
| Memory | `66b2fb9` | Seven offline tests and real BGE paraphrase search with live deletion/scope revocation. |
| Hands and Web | `4787c46`, `e7b6a8f` | Eleven tests. Descriptor-bound reads and no-replace publish. Human Firefox profile verified in native x86-64. Agent web disabled. |
| Guard | `080ac4c` and integration allowlist | Eight tests. Scoped grants, exact expiring one-shot approvals and revocation. Same-UID trusted client remains the boundary. |
| Fabric | `952a007` | Five tests plus separate CLI and real daemon lifecycle. Data-only document plugins. Executable integration, MCP and GitHub plugin pending. |
| Delta | `a935a20`, `f65a0ed` | Six standalone tests, real Qwen DeltaBench, persistent Intent RPC, selective repair and stale publication rejection in ARM64 user emulation. |
| Verification | `34ea5e9`, `e581104` | Thirteen separate-process runtime checks with scripted authorization fixture and genuine native GUI interaction independently recorded. Guest checks pending. |
| Licensing | `0905167` | Four SBOM tests and model artifact hashes. MIT retained. Image inventory requires final guest packages. |

Integration compile and validation run through the locked Cargo graph. Phase II
IPC smoke verifies event-driven FTS, Intent reuse, fresh artifact verification,
plugin revoke/remove and durable state. The live Qwen integration exercised both
document reads before producing the correct source facts and an approved file.
The report and Firefox GUI captures are genuine native x86-64 compositor output.

The integration review tightened source checks after staging, kept a worker slot
until cancellation exits the task, and distinguished prepublication failures
from uncertain effects. Arbitrary external writers remain outside the
transaction boundary. The standalone SmolLM2 DeltaBench pilot failed content
verification. The later pinned Qwen benchmark passed seven equivalent output
comparisons and eight negative conditions. See
[DeltaBench evidence](components/delta/evidence/).

# Genesis build status

The final ARM64 ISO passed a cold UEFI boot, packaged daemon startup, native
Konsole launch and the guest IPC, scoped retrieval and persisted workflow
smoke. Its SHA-256 and exact guest transcript are in `evidence/`. The x86-64
artifact is an independently tested runtime bundle. Browser automation and
public release publication remain open.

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

## Specialist verification received

| Agent | Commit | Verification | Remaining |
| --- | --- | --- | --- |
| Liquid | `bef7457`, `81dafbf` | Four native Qt/offscreen socket tests, launcher screen capture, desktop entry validation | Real-daemon GUI integration and KDE shortcut |
| Core | `cc123f9` | Five real-socket tests, strict Clippy, release build and host CLI smoke | Integrated guest verification |
| Mind | `2e6d5c4` | Four tests, strict Clippy, direct llama.cpp + SmolLM2 live CPU inference | Integrated local inference and live cloud verification |
| Swarm | `7a4eaca` | Six tests, strict Clippy | Integrated persistence and replay smoke |
| Memory | `6565077` | Three tests, strict Clippy, scope revocation, symlink, hard-link and traversal coverage | Guest indexing |
| Hands | `6bbf79d` | Four tests, strict Clippy | Launch fixed KDE binaries in guest, browser disabled |
| Guard | `271b201`, `5ba4efb` | Two authorization matrix tests, strict Clippy | Integration; same-user IPC establishes UID only |
| Foundation | Active | Fedora KDE ARM64 media reached guest systemd under QEMU TCG | Customized image, KDE session and application workflow |

All eight specialist assignments have been dispatched. A verifier and a benchmark
specialist have also started. The standalone host Core benchmark used 1,000
measured Unix-socket ping round trips after 50 warm-ups. Median was 48.4 µs and
p95 was 111.4 µs. Fedora comparison and desktop idle measurements are pending.

## Integrated host verification

- Independently reran 24 Rust component tests, formatting and strict Clippy
  across Core, Mind, Memory, Swarm, Hands and Guard. All passed.
- Integrated debug compilation and strict Clippy passed. Offline smoke passed
  scoped FTS5, default deny, file snippet minimization in workflow logs, stored
  task status after process restart and replay.
- Live local inference over real IPC passed with llama.cpp and SmolLM2 on x86-64.
  A geography prompt returned “The capital of France is Paris.” An earlier
  arithmetic prompt returned an incorrect answer. The integration test checks
  provider transport and real model text.
- Liquid `542d8a6` passed native Qt interactions against the real daemon,
  including scoped retrieval, workflow execution and replay. Captures are
  under `evidence/`. The offscreen test used Qt software rendering.
- Foundation pipeline through `7cd41d5` staged and booted a fixture to systemd.
  The ARM64 production daemon cross-build and the real desktop boot are separate
  release checks.
- License work `faad6d0` generated notices for 118 locked runtime/build packages.
  Original code is MIT. Fedora and PySide redistribution terms are documented.
- Benchmark harness `3748735` ran against the integrated debug daemon on Debian.
  This host was under build load. A matched Fedora guest comparison remains pending.
- Official subsystem PRs #1 through #7 are open. Integration PR #8 is draft.

## Release candidate artifacts

- AArch64 static and x86-64 glibc release daemon and CLI builds succeeded.
- Both runtime archives contain the native palette, daemon, CLI, user service,
  install instructions and license notices. Both archives passed SHA-256 checks
  and tar content inspection. See `evidence/RUNTIME-SHA256SUMS`.
- The x86-64 release daemon passed the full offline smoke. The AArch64 release
  ELF passed the same smoke under QEMU user emulation. This exercises the
  daemon and client protocol against the host kernel.
- The x86-64 release daemon host benchmark measured 4,211 KiB PSS and no idle
  CPU ticks in 10 seconds, with a 0.113 ms median IPC ping and 24.7 ms median
  workflow observation time. Host CPU was around 80% busy during the run.
- Stock Fedora and the Foundation fixture reached the ARM64 kernel and systemd.
  The live root initially waited on `dev-mapper-live-rw` in dracut. Foundation
  is investigating under full-system emulation. [Foundation PR #9](https://github.com/tahirmahm/neinOS/pull/9)

## ARM64 guest integration

- Candidate ISO `bcbc33bc7b0b97da320e43f6f700d6409f7243da9fc0c3fa2e078bb61722d742`
  passed its media check and booted via UEFI into offline Fedora KDE 44.
- Native Plasma Wayland, SELinux enforcing and the packaged user daemon were
  observed in the guest. The full IPC, FTS5, workflow and persisted replay
  smoke passed. See `evidence/arm64-guest-smoke.txt`.
- First boot started the daemon before Plasma exported its display environment.
  Konsole launch worked following a restart after Plasma was ready. The actual
  guest framebuffer shows the packaged palette and Konsole.
- The user unit and image staging now bind the daemon to the Plasma graphical
  session. The revised image is undergoing a cold boot to verify the fix.
- GitHub rejected release asset upload with HTTP 401. The release remains a
  draft. Checked artifacts are available through this task's private Cloud
  download endpoint.

## Cold-boot regressions and fixes

- Revised image `a543a7b73e9c8a0ff63cb9a75e9bf0b9d9d6548041b748d2196ef49b5c4fe28b`
  cold-booted into Fedora and its packaged daemon responded. Plasma registered
  and executed the global `Meta+Shift+Space` shortcut in the real ARM64 guest.
- Starting with `graphical-session.target` alone still raced Plasma's display
  export. The next Hands commit, `76e68ed`, adds a launch-time fallback that
  accepts one same-UID Wayland socket in the private runtime directory and
  rejects ambiguity, symlinks and unsafe permissions.
- Both release binaries rebuilt. The updated Hands suite passed five tests.
  Integrated formatting and strict Clippy passed. ARM64 user-mode and x86-64
  release smoke passed, and the final x86-64 release daemon returned real text
  through the local inference model. Both runtime archives were repacked and
  their checksums verified.

## Final ARM64 optical verification

- The final ISO `3e5fff77a9473741872c8d51e265d554f6760d529d26d84bda5f0ee7b4c9bd1c`
  passed its embedded media check and cold-booted under QEMU 10.0.13 TCG using
  ARM64 UEFI, four vCPUs, 4 GiB RAM and no network device.
- The packaged systemd user unit started the daemon with SELinux enforcing
  and no inherited display variables. After the unique Wayland socket
  appeared, the unchanged daemon launched Konsole through its typed IPC.
- The deployed binary independently passed permissions, registry, denial,
  authorized FTS5, workflow execution, persisted status and replay.
- The first stock Fedora benchmark attempt booted to a text login, but
  concurrent VM memory pressure forced it to stop before an idle measurement.
  A sequential retry reached a running Plasma shell and produced the loaded
  stock measurements documented below.

The final optical image also passed the real global shortcut test. The captured
framebuffer shows the native palette alongside the Konsole window spawned by
the cold daemon. See `evidence/arm64-final-desktop.png`.

## Final ARM64 daemon measurements

The exact release daemon ran the committed benchmark in the Fedora ARM64
guest. Median fresh startup was 858.64 ms (5 runs), median Unix socket ping was
9.850 ms (1,000 round trips) and median persisted ping-and-search workflow
completion was 344.27 ms (20 runs). Daemon memory was 3,152 KiB PSS. The guest
was 99.36% busy in the daemon idle sampling window, so these are loaded TCG
measurements. The single observed kernel, initrd and systemd boot time was
6m 4.115s, excluding UEFI and readiness of the Plasma desktop.

## Stock Fedora comparison

A stock-only retry gathered a comparable configuration sample with the
original Fedora ISO. Reported systemd boot totals were 218.367 s for stock
and 364.115 s for Genesis under TCG. CPU remained heavily loaded in both
guest sampling windows, so there is no verified steady-idle result.
See [benchmark comparison and raw data](evidence/ARM64-BENCHMARKS.md).
