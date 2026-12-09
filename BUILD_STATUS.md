# Sprint IV integration

Sprint IV closed on 9 December 2026 at the existing EC2 internal engineering candidate. The integration branch is `sprint4/integration`. The tag `sprint4/ec2-handover` pins the source and collected evidence for this handover. [Complete and Core downloads](docs/kern/utm-internal-candidate.md) · [Gate ledger](evidence/sprint4/gates.md) · [Continuation handover](docs/kern/continuation.md)

# Sprint III build status

Baseline `d9f7fc826f72dc718e68a090ceb28d305988fac8` on `sprint3/integration`. The founder's M1 UTM result confirms boot and ordinary browsing. Scope, visual quality, controls, agents and workflows remain product acceptance work. Refer to the [Sprint III brief](SPRINT_III.md) and [shared contracts](contracts/sprint3.md).

## Sprint III closeout

The founder rejected the latest appearance and closed further Sprint III visual work. The native experiments and their existing evidence are archived in separate branches. Complete image packaging stopped at staging. The stable engineering ref is `sprint3/checkpoint`. [Engineering handover](docs/sprint3-handover.md) · [Archived visual contract](contracts/sprint3-visual.md)

The existing revision 2 disk and independent evidence are preserved. The same sealed disk, tested with the NEON QEMU CPU profile and no network, completed the authorized two-source report. Three real model calls produced the two facts, and the reviewed 69-byte file was saved with SHA-256 `bc6d7333ccc4a81d3182f2ba403274d734a1d338a1190379350f9b5bcd554b28`. [Independent runtime review](components/verification/evidence/sprint3-candidate-2-guest-review.md)

Closeout passed 65 Rust tests, 27 Python tests, 13 independent broker checks and four Core and Delta IPC smoke runs over x86-64 and ARM64 user emulation. One optional embedding test was ignored. The authenticated GitHub payload was read back in full and matched the sealed bytes and sidecar. [Closeout result data](evidence/sprint3/handover-regressions.json)

| Workstream | Assigned directory | Current status |
| --- | --- | --- |
| Design | `components/liquid/design/` | `507e1f5` implements shared controls and gallery. Verified 11 native states at each scale. Reviewed local Apple-reference skills installed. |
| Materials | `components/liquid/materials/` | `5faea32` verifies Solid on native labwc and records all six pinned alternatives. Backdrop effects remain unavailable. |
| Desktop | `components/liquid/shell/` | `c7c59c6` verified host-native dock reorder, restore, workspace and dark window decorations. |
| Settings | `components/liquid/settings/` | `2958262` verifies persisted settings, scale acceptance and rollback on Wayland. Preflight exercised actual virtual audio and first run. |
| Intelligence | `components/liquid/intelligence/`, `components/mind/` | `1f677e7` and `07bbe9c` verify host-native report approval/cancel and compact geometry. Preflight installed and started the ARM model graphically. |
| Workflows | `components/liquid/workflows/` | `db91a6d` verifies native saved workflow selection, replay, local report and selective repair on the host. `d9bb248` starts the configured model before a saved report and verifies the readiness boundary. |
| Fabric and Guard | `components/liquid/plugins/`, Fabric and Guard | `78a3fee` and `e0bddb2` implement reviewed data-only lifecycle. The independent broker suite passed 13 checks after the scope revocation fix in `6e1b7f5`. Same-user isolation remains open. |
| Foundation | `components/foundation/` | `f99fb9d` boots the 16 GiB persistent preflight and records display, audio and guest-local model verification. |
| Verification | `components/verification/` | `e655361` audits the packaged preflight using the reviewed native design skills. Independent verification cold-booted the sealed candidate and observed the SVG, dark title bar and 125% setup footer fixes. |

## Exact preflight and integration checks

- Delta V5 was cold-booted unchanged using a disposable child. The daemon was healthy. Agent methods were absent before scope setup. A deterministic workflow succeeded through IPC. [Baseline reproduction](evidence/sprint3/delta-postmortem.md)
- The 973,078,528-byte preflight used source `909a7356220214a3873208244491fd9ea6870c94` with the signed Foundation layer. It booted graphical setup, rolled back and kept real 125% choices, adjusted the VirtIO sink and created an independent ARM64 model runtime on loopback. [Preflight evidence](components/foundation/evidence/sprint3-preflight.md)
- The independent visual reviewers identified a missing Qt SVG image decoder, a static light title bar, a tooltip covering Control Centre and partial setup footer overlap. The signed decoder, dynamic compositor theme and scoped sizing changes are staged for exact-image verification.
- The developer-side view and provider reports establish real execution behind the runtime boundaries. Physical M1 testing, compositor optics, and all unexecuted installed-image acceptance steps remain open.
- Independent defensive review found that removing project access passed an empty path to the index and stopped Core. The daemon normalizes that setting as unconfigured. A separate-process smoke verifies that clearing scope removes prior hits while Core stays available.

## Sealed ARM64 development candidate

- The standalone 16 GiB QCOW2 built from `efd2b2a13476bf7b52194e33d78fa413c1290c67` is 972,292,096 bytes. `qemu-img check` found no errors. SHA-256 `6e2ac73643e9ae62994587e03db97fa918bcbb0774881532d3192878d723161c`.
- The locked Rust rerun had 63 passing tests, zero failures and one optional embedding test ignored. The Python rerun passed 25 tests across model setup, Settings, report readiness, material probes and software inventory. [Exact-source checks](evidence/sprint3/exact-source-checks.md)
- The official delivery workflow verified the complete LFS object and attached both draft assets. A fresh, authenticated full download matched the exact length and SHA-256 and passed `qemu-img check`. GitHub users with repository push access can retrieve the draft. [Delivery verification](evidence/sprint3/delivery.md)

## Independent installed-image feedback and revision 2

- The first candidate completed graphical setup at 125%, installed the verified model from read-only media offline, opened Control Centre and ran and replayed a saved file-search workflow. The reviewer also saved both source documents in Mousepad and retrieved one using Intelligence with inference disabled. [Candidate 1 evidence](evidence/sprint3/candidate-1/)
- The original 25-second turn budget ended a real guest-local report before approval. The ARM64 screen and separate status query confirmed the timeout. The updated document runner and HTTP client preserve bounded execution, cancellation, scoped reads and review while accommodating slower CPU inference. `79bb6b6` adds slow-turn and aggregate-deadline tests. [Exact failed run](evidence/sprint3/candidate-1/agent-deadline.png) · [Independent security regression](evidence/sprint3/guard-fixture-candidate-2.json)
- The first candidate also exposed low breadcrumb contrast at 125% dark and a command launcher that timed out a live GUI app. `5cd34cb`, `1d18b25` and `b3a2072` fix those defects. Native host trials kept a terminal window open beyond the former timeout and exercised both picker themes. `2b7e23c` preserves actionable timeout guidance for reports launched from Workflows.
- The rebuilt static ARM64 daemon has SHA-256 `2ce14ca8419467b2af6a9349c6d3c092b5cf633fa6a7fb30f5c38be899bee725`. Revision 2 built from `2b7e23c31c6355dd1029aae001ed639847adc4d8`. Its 16 GiB QCOW2 is 972,488,704 bytes with SHA-256 `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9`. The checksum and image structure checks passed. Independent normal EFI boot reached Setup from a fresh writable child. [Revision 2 source checks](evidence/sprint3/exact-source-checks.md#revision-2-rerun)
- The revision 2 GitHub draft is ready for authenticated download. Readback retrieved all 972,488,704 bytes and matched both the sealed disk and attached sidecar. Actual ARM64 review confirmed the dark picker contrast fix and Command opened the real editor while the model copied. [Distribution](evidence/sprint3/delivery.md#revision-2)
- Candidate 1 restarted with the model inactive, retained Dark appearance and 125% scale, replayed the saved workflow, and rendered its saved document in Firefox. The Cloud guest acquired a VirtIO DHCP address and default route. Direct public HTTPS failed in the guest and on the host. [Independent restart and browser review](components/verification/evidence/sprint3-candidate-1-guest-review.md#second-cold-boot)
- Revision 2's first virtual CPU still timed out on the multi-turn report. GUI cancellation and provider-side cancellation both occurred, and the project contained only its original sources after the attempts. A short real loopback completion succeeded at 0.564 generated tokens per second under the emulated SVE2 backend. The independent reviewer is retesting the same disk with the NEON backend. [Candidate 2 evidence](evidence/sprint3/candidate-2/)
- Two follow-up visual specialists reviewed the fractional panel repaint and 150% Settings geometry in isolated host Wayland sessions. The packaged repaint is visible in raw QMP and absent from the host focus sweeps. The 150% display watchdog restored the previous scale in the packaged guest. [Panel review](evidence/sprint3/panel-repaint.md)
- Revision 2 Live Projects demonstrated the deterministic Delta path in the installed GUI. One edited source changed the total from 9 to 13, reused two results and recalculated four. The operator approved two separate artifacts and read back both files. [Installed Delta evidence](evidence/sprint3/candidate-2/#live-projects)

# Phase II build status

Starting commit `4cce98d9537f4f42e0090288a2a974ca618a8654` from official `main`.
Genesis is preserved on `genesis-baseline`. Work proceeds on `phase2/integration`.
The founder's M1/UTM usability failures are open P0s. [Phase II release gates](RELEASE_GATES.md).

## Phase II workstream record

| Workstream | Verified commits | Evidence and current boundary |
| --- | --- | --- |
| Foundation | `7fb69db`, `7b27519`, `33f4cd9` | Signed persistent Debian ARM64 pipeline, consistent file modes, pinned SVG loader and offline package closure. |
| Liquid | `f363e98`, `97251dd`, `9855898`, `cd794a1`, `e6deda4` | Native labwc desktop, real dock/window focus, applications, scaling and Qt report confirmation. Five Qt tests and native x86-64 captures. |
| Core | `3c8608b` | Nine tests and real Unix socket health, descriptors and bounded event queries. Genesis RPC retained. |
| Mind and Swarm | `7157aeb` | Five Mind and twelve Swarm tests. Real Qwen planned two scoped reads and a report. Fully unrestricted agents and online research remain out of scope. |
| Memory | `66b2fb9` | Seven offline tests and real BGE paraphrase search with live deletion/scope revocation. |
| Hands and Web | `4787c46`, `e7b6a8f` | Eleven tests. Descriptor-bound reads and no-replace publish. Human Firefox profile verified in native x86-64. Agent web disabled. |
| Guard | `080ac4c` and integration allowlist | Eight tests. Scoped grants, exact expiring one-shot approvals and revocation. Same-UID trusted client remains the boundary. |
| Fabric | `952a007` | Five tests plus separate CLI and real daemon lifecycle. Data-only document plugins. Executable integration, MCP and GitHub plugin pending. |
| Delta | `a935a20`, `f65a0ed` | Six standalone tests, real Qwen DeltaBench, persistent Intent RPC, selective repair and stale publication rejection in ARM64 user emulation. |
| Verification | `34ea5e9`, `e581104`, `232d215` | Thirteen separate-process runtime checks with scripted authorization fixture. Independently checked native x86-64 GUI and real ARM64 Firefox, then diagnosed packaged service and Control Center failures. |
| Licensing | `0905167` | Four CycloneDX SBOM generator tests and model artifact hashes. MIT retained. Local models are optional and supplied separately by the operator. |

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

## Integration and regression checks

- The locked release builds produced x86-64 and static AArch64 runtimes.
  Both unpacked archives passed the Genesis and Phase II IPC suites. The
  AArch64 archive ran under QEMU user emulation. The tested daemon hashes
  are `4f7fd3eece4ee23ceedc98e5a4b9f83adfff47ec818ed1652d6ecd6f464634d2`
  and `f4a35ef1b96d0a2512258cecd5019b3662be2163bbde5d050b1ef42517c1aa5b`
  respectively.
- There were 63 passing Rust component tests, one separately executed opt-in
  BGE test, five Qt tests, four SBOM tests, 13 independent IPC fixture checks
  and nine standalone Fabric lifecycle checks. Labels describe separate suites
  that sometimes exercise the same capability. See [running evidence](evidence/phase2/)
  and [independent checks](components/verification/evidence/).
- V1 reached the console. The installed session wrappers and service unit
  inherited an overly restrictive build umask. V2 repaired the modes and
  reached the native desktop, but exposed duplicate vendor bars, an unsupported
  CSS color form, missing SVG support and an indexing failure in the installed
  service. V3 used GTK-compatible Frost colors and disabled the vendor bar.
  V4 included Debian's signed SVG loader and the bundled PNG Control Center
  icon.
- In V4 the verified guest kernel returned a descriptor for `openat2` and
  systemd returned `ENOSYS` with `RestrictSUIDSGID=yes`. The service fix in
  `0e39443` permits the scoped broker's required syscall while keeping the
  existing no-privilege-gain rule, private temporary directory and umask.
  See [native ARM64 diagnosis](evidence/phase2/arm64-v4-seccomp.png).
- The integrated Qwen Intent test initially rejected a model identity with
  an invalid separator. `f9f1fac` supplied the canonical identity. A cost edit
  reused the previous model result and recalculated the total. Changing the
  color source invoked the local model again and produced an approved file
  with a verified digest. See [live trace](evidence/phase2/qwen-intent-smoke.txt).
- The draft DELTA GitHub release was created. GitHub's upload endpoint
  rejected the asset with HTTP 401. The source branch, build instructions
  and pinned package inputs remain available on the official repository.
- The sealed v5 ARM64 disk is 956,760,064 bytes. It passed `qemu-img check`
  and cold UEFI boot to the branded native desktop. SHA-256
  `da1b1757ea0ac4b63e4ab7ae1bc890c260fef26f919548d6e8da528a1625c05e`.
  [Guest screenshot](evidence/phase2/arm64-v5-desktop.png) · [Measurements](PERFORMANCE.md)
- The v5 image database identified 769 installed Debian packages. The
  six-column `dpkg-query` TSV extracted from the sealed ext4 filesystem
  has SHA-256
  `1b86f97f98e5adf8f18bca0776eecf43840b9eed99edf63153794c8ffe261ade`.
  The CycloneDX report inventories those packages and the locked Rust graph.
  The signed build cache matched the allowlist of all 446 inputs. Independent
  review tightened subsequent seed generation in `4e7e2e7` and tested that
  unlisted packages and bad checksums cannot reach the local APT index.
- The exact x86-64 release binary passed all thirteen scripted-provider IPC
  checks on replay, cancellation, scope and brokered plugin execution.
  [Exact release results](evidence/phase2/native-release-ipc.json)
- The installed v5 service retained its no-privilege-gain safeguards and
  indexed the private fixture through the normal socket. A clean reboot of
  the same writable QA child retained the 125% GUI setting and authorised
  lookup. The saved workflow was recovered and replayed successfully with a
  new ID. [Before and after records](evidence/phase2/arm64-v5-persistence.json)
- The unprivileged ARM64 guest's packaged Phase II smoke passed FTS updates,
  selective Intent repair, stale-effect denial, verified create-new, plugin
  lifecycle and restart. The first run rejected group-writable synthetic
  sources created by the interactive umask. The retry used `umask 077` and
  kept the ordinary scope policy. [Guest smoke](evidence/phase2/arm64-v5-offline-smoke.txt)
- The v5 native Qt palette displayed the actual authorised fixture via the
  installed daemon. Normal Firefox ESR created a fresh writable profile and
  rendered a local HTTP 200 page. Offline launch also opened a separate
  Mozilla privacy-policy tab. [Palette](evidence/phase2/arm64-v5-palette-search.png)
  · [Browser](evidence/phase2/arm64-v5-firefox.png)
- Three normal UEFI launches reached the exact v5 desktop using two fresh
  writable children and a reboot of the first child. The second fresh
  child brought up the real application launcher.
  [Frame timings](evidence/phase2/arm64-v5-boot-times.txt)
  · [Launcher](evidence/phase2/arm64-v5-fresh-launcher.png)
- The fourth QA boot used a separate exact-v5 writable child and a restricted
  connection to the pinned Qwen server on the x86-64 host. The unprivileged
  packaged ARM64 daemon selected two authorised reads, proposed the correct
  facts and published a digest-verified file under one-time approval. Stale
  source, concurrent destination and revoked approval checks passed. The
  receipt survived restart. The first run rejected group-writable QA fixtures.
  The private-permission retry passed in 18.400 s of guest wall time.
  [ARM64 model smoke](components/verification/evidence/arm64-v5-model-observations.md)

# Genesis build status archive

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
