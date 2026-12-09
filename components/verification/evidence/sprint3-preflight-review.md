# Sprint III independent visual review of ARM64 preflight

Reviewed on 2026-12-09 UTC. Foundation built `neinos-0.3-preflight.qcow2` at staging commit `909a7356220214a3873208244491fd9ea6870c94`. The sealed candidate is 973,078,528 bytes with SHA-256 `7d96ae56db3a9fbd136c091735bdccfd9b90c2f43c51a6e5121af60498ff9370` and 16 GiB virtual size. These findings are for that candidate. The reviewer did not operate Foundation's live QEMU. The actual screenshots came from Foundation's writable child via QMP framebuffer capture under ARM64 QEMU TCG, 1280×800 physical display, virtual sound and offline removable model media. This is a software-emulated ARM64 observation. Apple M1, UTM and accelerated graphics remain unverified.

Applied the locally reviewed `apple-ui`, `liquid-glass` and `macos-app-design` skills with the neinOS native review notes, approved n/9 reference, and Apple's Overview, Materials and Designing for macOS guidance. The design review assesses a visually separate control layer, legible opaque content, deliberate information hierarchy, predictable interaction, accessible focus and composition throughout resizing. [Apple HIG](https://developer.apple.com/design/human-interface-guidelines/) · [Materials](https://developer.apple.com/design/human-interface-guidelines/materials) · [Designing for macOS](https://developer.apple.com/design/human-interface-guidelines/designing-for-macos)

## Confirmed candidate observations

| Area | Observation |
| --- | --- |
| Empty desktop and dock | The original n/9 lockup, monochrome primary actions, restrained top bar and single centered five-item tray are recognizable. Icon centers are evenly spaced and the tray remains balanced after scaling. The Solid tray reads as a single navigation surface against the photograph. The static frames cannot establish drag, window focus, reduced motion or persistent ordering. |
| First-run hierarchy | The primary Continue and optional Open desktop paths are legible, with conservative whitespace and tidy grouping. The large welcome heading duplicates the compositor title. The appearance sample lacks its expected mark and the display step uses an overly technical virtual connector name. A graphical password or account creation step was absent from the observed screens. |
| Appearance and type | Changing to Dark recolors the menu bar, dock and native content. The labwc titlebar remains near-white, leaving a discontinuity at the edge of the dark window. Typography is readable in both reviewed scales. Exact per-surface font selection, accessibility roles and keyboard traversal need interactive verification. |
| Display and rollback | Foundation initiated 125% through the actual GUI. The confirmation appeared and the display returned to 100% when left unconfirmed. A subsequent saved 125% frame shows the first-run window shifted right and touching the bottom edge. The dock overlays the right edge of Back. Continue is visible in that frame. 150% packaged layout remained unverified at this stage. |
| Control Centre | The actual dark 125% panel arranges Connections, Sound and Appearance in a clear sequence. Foundation adjusted the visible slider with the pointer and the packaged service reported volume `0.76` for the VirtIO sink. The current level remains visually discernible. Four icon-only buttons appear blank and the panel leaves substantial unused space below its final label. |
| Brand assets | Expected vector artwork in the Qt onboarding heading and appearance sample is missing in the preflight frames, while shell branding and dock artwork render. A guest terminal check confirmed the expected image decoder plugin file was missing. Foundation added the signed ARM64 `qt6-svg-plugins` package at `3c4687e`. The final package needs a new visual check for restored artwork. |
| Material fidelity | This candidate establishes a coherent opaque fallback. The screenshots establish neither compositor backdrop sampling nor refraction. The off-white and charcoal content frames remain easy to read on the high-contrast photograph. |

## Evidence identifiers

Original framebuffer captures are in the Foundation QA workspace. The status identifies observations from each frame and its unmodified PNG checksum.

| Screenshot | SHA-256 |
| --- | --- |
| `preflight-first-boot.png` | `e461abf95f5f1d4738ffb3b2607804499a9d7f2b4b4c3dc10a63bc3c3cc1e747` |
| `preflight-dark.png` | `ef755a8daa6ee22f273829b823514b9921db787e13d89cb0671e329005095483` |
| `preflight-display-after.png` | `c6609807e88f05377da55a17898f9194b2218b2e9549a3f4377f1ce6eca3a3e3` |
| `preflight-scale-state.png` | `e81f22b34fa9014ba924fe7549edf5d9fdcd9241c76503acf11533ad37225f62` |
| `preflight-scale-kept.png` | `ca70cf35e494ac1489ad7524c55fc21606999a8d13801f0f50148e29c4b92d32` |
| `preflight-scale-confirmed.png` | `22b3166746e0486a057517abba02294c31607df4105869d0eb0f3cf2e9ce9f7c` |
| `preflight-volume-adjusted.png` | `6daf352e0c2089855302e9270dd2f4bb80740088535fc6a3ce8bf41a2f9be4b1` |
| `preflight-abi-and-services.png` | `e3af45e266f11381998a8753b6f4f72b67d77ada69cefdb1d9ba446baf6ce75d` |

The named `preflight-scale-kept.png` frame follows an unconfirmed transition and shows the return to 100%. The distinct `preflight-scale-confirmed.png` frame shows the successfully kept 125% preference.

## Preliminary release gate disposition

| Gate | Candidate disposition |
| --- | --- |
| 1 Visual coherence | **Partial.** Native default desktop changes reviewed. Scale overlap, titlebar inconsistency and missing Qt graphics require retesting. Full packaged interface review remains open. |
| 2 Genuine materials | **Fail.** Solid is visible. No packaged proof of distinguishable compositor-backed Liquid and Frost. |
| 3 Everyday usability | **Partial.** Packaged onboarding, scale and volume respond. Blank icon actions hinder Control Centre use. Other GUI journeys remain open. |
| 4 Standalone intelligence | **Unverified.** Packaged models and an approved model-driven output still need demonstration. |
| 5 Working workflows | **Unverified.** Creation, saved replay, cancellation and outputs still need packaged GUI evidence. |
| 6 Delta | **Unverified.** Selective repair still needs packaged GUI evidence with source edits. |
| 7 Security | **Unverified in this review.** Independent evidence needs a bounded test scope and remaining isolation limits. |
| 8 Performance and persistence | **Partial.** Packaged cold boot reached first-run by the first saved frame 90.823 seconds after launch. This single sample is an upper bound on the time to the visible frame. Continued interaction and persistence across restarts remain open. Software emulation timings apply only to this environment. |
| 9 Distribution | **Unverified.** Require the final sealed image and checksum from a newly downloaded copy. |
| 10 Founder acceptance | **Pending.** The founder owns M1 UTM acceptance. |
