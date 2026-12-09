# Sprint III independent ARM64 candidate 2 review

Candidate `neinos-0.3-sprint3-arm64.qcow2` was built from `2b7e23c31c6355dd1029aae001ed639847adc4d8`. The sealed distribution file measured 972,488,704 bytes with SHA-256 `9eb294570c575ae66871d14a368c50917808766b00bacd2638025706323fb6b9`. The tester matched the whole file against that checksum before starting a fresh writable child. The first independent QA child and its evidence were retained separately. [Candidate 1 report](sprint3-candidate-1-guest-review.md)

The host was x86-64 Codex Cloud with a four-CPU quota. The ARM64 guest ran in QEMU 10.0.13 TCG with EDK2, four emulated vCPUs, 4 GiB RAM, VirtIO GPU, a 1280×800 framebuffer and VirtIO sound. The fresh child used no NIC and had removable read-only media with the exact optional Qwen GGUF. The candidate had no private relay available. [Guest acceptance checklist](../sprint3-guest-acceptance.md)

The review applies the installed `apple-ui`, `liquid-glass` and `macos-app-design` skills, the approved neinOS identity and Apple HIG to actual native framebuffer captures. The main regressions under examination are the Dark model picker, deterministic Command launch and authorized agent report. [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/) · [Materials](https://developer.apple.com/design/human-interface-guidelines/materials)

## First cold boot and UI regressions

- The first saved Setup frame arrived 88.768 seconds after starting QEMU. This is a visible-frame upper bound on this TCG host. Setup applied Dark to content, dock, bar and labwc chrome and kept 125% after the timed confirmation. The footer stayed fully reachable above the dock.
- The actual Qt model import dialog had readable breadcrumb text, selected file row, filters and actions in Dark at 125%. This corrects the Candidate 1 light-on-white breadcrumb. Transient black or grey rectangles still appeared intermittently on the emulator's top-bar captures. Materials remain Solid.
- While the real GGUF was importing, the model-off Command pane launched Mousepad by its Text editor result. A QMP framebuffer comparison detected the actual Mousepad first frame by 20.480 seconds after pointer release. The detector required a 20% change in a fixed content rectangle and the captured frame changed 99.56%. The first-visible upper bound includes polling overhead. The window then accepted normal text editing, beyond the former five-second false timeout.
- The model became ready by 41.905 seconds after the Start click. It had been installed and verified in Models using the read-only GGUF media. Both document inputs were entered and saved using Mousepad. Control Centre and then Settings opened and responded while a real agent ran. An unconfirmed 150% display preview clipped the right and bottom edges of the already-open Settings application. The timer restored 125%. The selector briefly retained `150%` and subsequently refreshed to `125%`.

## Default emulated CPU model results

The two-document objective started at 06:36:26.033 UTC, remained active at 111.729 seconds and displayed the shorter-request timeout guidance by the observed frame at 165.417 seconds. The GUI produced no approval draft or file. A distinct second attempt entered Working and was cancelled using the actual Cancel agent control. Its cancelled state was visible by the first saved frame following the four-second capture delay. The authorized folder contained only the inputs at the subsequent operator check.

The registered llama server remained installed and running on the default QEMU `-cpu max`. Its loaded backend was `libggml-cpu-armv8.6_2.so`. Operator diagnostics after cancellation showed server RSS of 715,428 KiB and logged cancellation for server task IDs 0 and 3. A separate local-only diagnostic sent a short prompt with temperature 0 and a 12-token cap. Its actual response returned in 31.827 seconds. The runtime reported 24 cached prompt tokens, eight fresh prompt tokens in 12,003.773 ms and 12 completion tokens in 19,517.964 ms. Reported rates were approximately 0.666 fresh prompt tokens/s and 0.564 generated tokens/s. Basic local generation succeeded while the default-CPU document agent timed out.

## Native Delta selective repair

The Workflows app created a persistent Live Project named Release ledger using `release.txt` as the brief and a real `amounts.txt` authored in Mousepad. The first check calculated six results and used zero model calls. The GUI preview showed the unchanged green button brief and a total of 9 from 4 + 5. The tester approved and saved `ledger-initial.txt`. After editing the second number to 9, the next check detected one changed source, reused two prior results, recalculated four and used zero model calls. The reviewed revision showed 13 and was approved as `ledger-repaired.txt`, preserving the first file. Both file contents and their hashes were checked on disk. These are deterministic calculations, with zero inference calls in both runs.

| Approved file | SHA-256 |
| --- | --- |
| `ledger-initial.txt` | `9d463d6319a21d3c933e4e03f26f5878d7afe83039f8c4d03d79b5d762d5600e` |
| `ledger-repaired.txt` | `d393afcc6f850d4ad9c7119b70cacf7a0c6786b031d31adb4fdab892c6f6404b` |

To reproduce the first report-agent scope, the tester moved the three synthetic Delta-specific files to a separate private folder after verifying them. The agent folder again contained only the unchanged `cutoff.txt` and `release.txt`. The first boot then shut down cleanly.

## Same-child TCG comparison with SVE and SME disabled

The next EFI boot kept the same sealed image and writable child, no transfer disc and no NIC. The coordinator approved the operator's QEMU-only `-cpu max,sve=off,sme=off` change. This comparison checks the effect of those emulated CPU features. Apple Silicon acceleration remains unverified.

Dark, the 125% layout, model installation and selection, project authorization, and the previous cancellation and failure history persisted. The tester started the installed model through Models, entered the same two-document objective and submitted it through the Agents tab. The loaded backend was `libggml-cpu-armv8.2_2.so`.

The GUI still showed Working at 204.364 seconds and displayed Ready for review by 271.921 seconds after submission. The review showed three model calls, two authorized reads, `release.txt` and `cutoff.txt` as sources, and the correct proposed facts. The button color was green and deployment began at 09:30 UTC. Approve and save posted the Saved result. Open saved report displayed both exact reviewed lines in Mousepad. An independent readback verified 69 bytes, SHA-256 `bc6d7333ccc4a81d3182f2ba403274d734a1d338a1190379350f9b5bcd554b28`, and absence of `Cancelled report.txt`.

This verifies the scoped standalone report journey on the SVE/SME-disabled TCG profile. The default TCG profile failed the same report. The edited Delta fixtures remain preserved in the sibling private folder. The guest shut down normally, and the sealed image checksum still matched afterward. A third boot to check the approved report after restart was outside the current acceptance run.

## Candidate 2 gate recommendations

| Gate | Finding |
| --- | --- |
| 1 Visual coherence | **Fail.** The Dark picker and 125% setup regressions were fixed. Existing Settings windows still clipped when previewing 150%, transient redrawing artifacts remained in emulation, and the founder rejected the presented appearance. |
| 2 Genuine materials | **Fail.** The package displayed Solid. Distinguishable compositor-backed Frost and Liquid were unavailable. |
| 3 Everyday usability | **Partial.** Real GUI setup, scaled display rollback, Controls, Files and ordinary app launch worked. Graphical account enrollment and a full accessibility, dock and web-browser sweep on this candidate remain open. |
| 4 Standalone intelligence | **Pass on the tested SVE/SME-disabled ARM64 TCG profile.** Native offline installation, persisted model access, the two-source report, explicit approval and exact file readback are verified. The default TCG profile timed out. Physical M1 remains pending. |
| 5 Workflows | **Partial.** Native deterministic create, save and replay were observed on Candidate 1. Candidate 2 verified the shared Workflows app's Live Projects path. The full packaged model-backed workflow and cancellation journey remain open. |
| 6 Delta | **Pass for the scoped deterministic recipe.** One authored source edit caused two reused results and four recalculated results. Approved output changed from 9 to 13 with both versions still present and zero model calls. |
| 7 Security | **Partial.** Explicit approval produced exact bytes within the authorized project and cancellation produced no file. The broader agent isolation gate needs separate evidence. |
| 8 Performance and persistence | **Partial.** Appearance, 125% scale, model, authorization and task history survived restart in separate test configurations. TCG timing and input latency are bounded observations. M1 workload and post-publication cold restart remain open. |
| 9 Distribution | **Reported separately by the coordinator.** Local whole-image SHA-256 matched both before and after the test. |
| 10 Founder acceptance | **Pending.** No independent operator can establish the founder's personal M1/UTM acceptance. |

## Selected evidence hashes

The original QMP framebuffer captures are stored in the independent verification workspace. The `check`, `backend` and `files-verified` terminal captures are operator observations separate from the normal GUI journeys.

| Capture | SHA-256 |
| --- | --- |
| `01-first-run.png` | `439d0257719d3426287588ec3243ccd31d914d5f79b81a5d516a91ace86b72b4` |
| `03-setup-dark-125.png` | `70599f983e0e24ff5ae9630dd15df8868ad655b154a5c0052797431ff4e49b68` |
| `08-dark-model-picker.png` | `9729e7b2abc91827ac13a74e9cb8bb2097868d36931a27c5000ea3559f94687d` |
| `11-command-editor-first-frame.png` | `f679432c4290877d4e51b36b080f79d8b367d9d758815d68ecfc0dad3fc5768a` |
| `23-scale-150-preview.png` | `1c046aab78e3822319e2e98a1473b0ba4c4d9134b0fd77b6ead0daf78f5fb9e0` |
| `26-agent-after-settings.png` | `b5b6854897469c0bfd9fae1d2e0c88a9d74ce0ec479c3772babae2022f5f13e4` |
| `28-agent-cancelled.png` | `e85c4464b4c2f3d0c997e3ff05fae5328f305f8879411cb704541a27e81ac278` |
| `30-model-backend-and-cancellation-files.png` | `14d1a04d8aeac30be142656bbef882fc51f00e81a4a42dd76d7e96cd09e78986` |
| `32-direct-check.png` | `7bf7cc015a9dcdef73980644e17747b4f0013189ac9118b8e367d3b7de001fad` |
| `39-live-project-initial-review.png` | `d075cecbc5321e5dd328769914adae2aae118021c5d399b889094611ddb10bfa` |
| `43-delta-selective-repair.png` | `bf0b7c00becce005370f0bfe252c334d5cf6373512f733e7c93cb04b0e1a0891` |
| `45-delta-repaired-review.png` | `ab358ad9dfdc9f08af438a72e7f4487af07bdb6a0f55bf43426eb0b547b8e645` |
| `47-delta-files-verified.png` | `28fe1b3ad3d1da69b9fb870632be82de95cb92c865c3c83b09f68b1810aad98b` |
| `49-nosve-restart-desktop.png` | `a82b2ea17cb9b245ba9a940ae8ec6803554aa25881f000ad1b85860bca912608` |
| `51-nosve-persisted-model.png` | `2f149aaafeaf0133e22fc9e64a2e1f99a5a7269e470357e16fa244a3e629f852` |
| `54-nosve-agent-objective.png` | `1f8002626b3f1447b03d918d3ee2c988a94933ee4cf5ceda9d8574e7c391a3da` |
| `59-nosve-backend-progress.png` | `8ad9d55a154cebb1a8bef8ec23a107659cf2e5d193aa79b1f7c9f276c5267484` |
| `62-nosve-agent-review.png` | `1b98d8bf7fb7fbe0085a745a935028357b6e404b91fe31d526e741086f3afbed` |
| `63-nosve-agent-approved.png` | `7515bb97ffcbcc89cce686b025674212c0a65432ac01edf5d9514d5512fadcb6` |
| `64-nosve-opened-report.png` | `365be0e0934aca83636744b2c472cee3a6c135b1d2ce20b31d8e1897a9239c93` |
| `65-nosve-report-bytes.png` | `18ef3f47b2330a081efbf988ee25be41eb38a3ac63e5b8c3853134067a7126a7` |
