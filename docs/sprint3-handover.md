# Sprint III engineering handover

Use the official repository’s `sprint3/checkpoint` ref as the Sprint IV engineering starting point. The verified Delta baseline was `d9f7fc826f72dc718e68a090ceb28d305988fac8`. The Sprint III visual gate failed founder review. PR #12 remains a draft and the delivered disk is an engineering reference. The checkpoint preserves the Sprint III runtime and build path. The exploratory visual branches are archived separately. KERN / VEKTOR and the next approved visual system are Sprint IV scope. [Checkpoint branch](https://github.com/tahirmahm/neinOS/tree/sprint3/checkpoint) · [Draft PR #12](https://github.com/tahirmahm/neinOS/pull/12)

## Verified engineering reference image

| Item | Verified value |
| --- | --- |
| Image | `neinos-0.3-sprint3-arm64.qcow2` |
| Build source | `2b7e23c31c6355dd1029aae001ed639847adc4d8` |
| Download length | 972,488,704 bytes |
| Virtual disk | 16 GiB, persistent Debian 13 ARM64 |
| SHA-256 | `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9` |
| Delivery | Authenticated GitHub draft `474770892`, image asset `854078508`, checksum asset `854079845` |

The closeout retrieved the checksum and all image bytes from GitHub and compared them with the sealed disk. Run `shasum -a 256 -c neinos-0.3-sprint3-arm64.qcow2.sha256` with both files in the same folder. The UTM configuration uses an ARM64 UEFI VM with four vCPUs, 4 GiB RAM, VirtIO disk and VirtIO GPU display. Boot a writable copy to retain guest state. Repository users with push access can retrieve the draft. [Image](https://github.com/tahirmahm/neinOS/releases/download/untagged-1cf0f9725fcad21f6972/neinos-0.3-sprint3-arm64.qcow2) · [Checksum](https://github.com/tahirmahm/neinOS/releases/download/untagged-1cf0f9725fcad21f6972/neinos-0.3-sprint3-arm64.qcow2.sha256) · [Build, UTM and recovery instructions](../components/foundation/SPRINT_III.md) · [Delivery evidence](../evidence/sprint3/delivery.md#revision-2)

## Preserved behavior

| Area | Evidence and scope |
| --- | --- |
| Core, Guard and memory | Local v1 IPC, typed capability registry, project-scoped FTS, bounded execution, approval, cancellation, revocation and conflict handling. Revoking project access clears old index hits and leaves Core healthy. Semantic infrastructure and its optional provider path are preserved. [IPC contract](../contracts/sprint3.md) · [Security boundary](../SECURITY.md) |
| Standalone Intelligence | The exact reference guest installed and started pinned Qwen offline. On the NEON QEMU profile, a report read two authorized documents in three model calls, showed the exact proposal, received GUI approval and saved the correct 69 bytes. A separate cancellation left no report. The resulting SHA-256 was `bc6d7333ccc4a81d3182f2ba403274d734a1d338a1190379350f9b5bcd554b28`. [Independent installed-image evidence](../components/verification/evidence/sprint3-candidate-2-guest-review.md) |
| Workflows and Fabric | The native offline search recipe was created, run, saved and replayed after clean restart with the model inactive. The saved-report readiness path is covered by targeted tests. Fabric's native manager and data-only lifecycle are covered by host UI and broker tests. Packaged model-backed workflow replay and executable plugin isolation remain open. [Restart replay](../evidence/sprint3/candidate-1/workflow-after-restart.png) · [Broker regressions](../evidence/sprint3/handover-regressions.json) |
| DELTA | Installed Live Projects detected one edited input, retained two results, recalculated four and changed the reviewed total from 9 to 13. Both approved artifacts were read back, with zero inference calls in either run. Standalone Delta and the prior benchmark data are retained. [GUI evidence](../evidence/sprint3/candidate-2/#live-projects) · [DeltaBench](../components/delta/evidence/) |
| Persistence and everyday use | Normal EFI cold boots retained appearance, 125% scale, authorized scope, model state and task/workflow history. Firefox rendered the exact persisted local document. Core used 5,448 KiB PSS in the candidate 1 sample with 354 MiB guest memory used and one diagnostic terminal. [Verification](../components/verification/evidence/sprint3-candidate-1-guest-review.md#second-cold-boot) · [Measurements](../PERFORMANCE.md) |

## Closeout regressions

The code tree under test was `d2b70468a2fbe87125130f77b48e5bfea36531b1`. The checkpoint adds documentation and recorded results to that tree. The locked Rust rerun had 65 passes, zero failures and one optional embedding test ignored. The Python rerun had 27 passes and zero failures. The separate-process x86-64 broker fixture had 13 passes, including the plugin manifest case. Core and Delta IPC smoke passed on both the exact x86-64 binary and the static ARM64 binary under QEMU user emulation. Seven package and VM scripts passed shell syntax checks. The QA runner was checked to emit both the default CPU and the explicit SVE/SME-disabled profile. [Recorded commands and source results](../evidence/sprint3/exact-source-checks.md) · [Closeout result data](../evidence/sprint3/handover-regressions.json)

## Open defects and test boundaries

- The founder rejected the Sprint III appearance. The reference disk runs labwc with Solid desktop materials. Its fractional repaint artifacts and incomplete display, dock, window, accessibility and system-control coverage remain open. Image packaging stopped at staging after the rejection. [Release gates](../RELEASE_GATES.md)
- The 150% live preview clips an already-open Settings window on the reference image at 1280×800. The watchdog restored 125%. The later source-only Settings fix passed matched Debian native tests for Keep, Revert, timeout and Setup. The checkpoint also keeps the source-only user service change that roots model backend discovery in the packaged directory. Both changes await exact installed-image verification. The published image remains tied to its separate build source. [Settings fix](https://github.com/tahirmahm/neinOS/commit/50997b222de0fd12ce7745b064ee78aa64c693fa) · [Model service hardening](https://github.com/tahirmahm/neinOS/commit/61bfe1e911042cb631edfa41befd488e1ff15e04)
- The default SVE2 TCG profile timed out on the report. With `NEINOS_QA_NEON=1`, the runnable equivalent of the successful test, the report reached review by the observed 271.921-second frame. This measures software emulation. Apple Silicon acceleration, physical M1 usability and a separate restart after the approved report remain pending. [Independent CPU comparison](../components/verification/evidence/sprint3-candidate-2-guest-review.md#same-child-tcg-comparison-with-sve-and-sme-disabled)
- Local Unix UID remains the Core trust boundary. Graphical password enrollment and hostile-process and executable-plugin isolation remain open. The browser received DHCP and loaded local content. Public HTTPS failed in the Cloud direct-egress trial. Ordinary public UTM browsing remains unverified for this image. [Security](../SECURITY.md) · [Known limitations](../KNOWN_LIMITATIONS.md)

## Archived visual experiments

These independent refs preserve implementation and measurement evidence for reference. Their source is separate from the checkpoint tree and the visual gate remains failed.

| Archive | Evidence retained |
| --- | --- |
| [KWin effect trial](https://github.com/tahirmahm/neinOS/tree/aa8ff13d81f96ecd664447eeaacf38448a64403c/components/liquid/rebuild/compositor/kwin) | A native X11 KWin 6.3.6 port measured approximately 19 px of edge displacement and 584 KiB compositor PSS above stock blur in one scene. The host Wayland trial used QPainter. ARM64 material validation was stopped after package-closure verification. |
| [MacShell and HyprGlass trial](https://github.com/tahirmahm/neinOS/tree/4ff145ec30308861eea83f549b1172c041249cce/components/liquid/rebuild/compositor/hyprland) | Native Qt launcher and actual Wayland focus. The matching Hyprland and HyprGlass pair could not start a usable renderer on this host. |
| [Native material probes](https://github.com/tahirmahm/neinOS/tree/e0a0ba5c41d73121463713409cf3ba300afb0a1e/components/liquid/rebuild/compositor/materials) | Measured Mesa shader displacement on application-owned input and actual Wayfire startup constraints. |
| [Parallel shell](https://github.com/tahirmahm/neinOS/tree/9a7bd8e90465077e062ad186d6bf8793124a0d4e/components/liquid/rebuild/shell) · [Parallel apps](https://github.com/tahirmahm/neinOS/tree/b9a5c4f8d7226888bdcb469fb307774145009446/components/liquid/rebuild/apps) | Native experimental menu, dock, Control Centre, Settings and Intelligence code and raw captures. Independent host captures used Solid. |
| [Shared Qt trial bridge](https://github.com/tahirmahm/neinOS/tree/7cf884c36ac94e5e75901a73338228702673e937/components/liquid/rebuild) | Experimental visual tokens, geometry and compiled KDE effect bridge. The integrated window registration smoke remained incomplete. |

The original design provenance and Apple HIG review are retained. [Source audit](../.agents/skills/SOURCE_AUDIT.md) · [Renderer decisions](adr/0003-upstream-shell-materials.md)
