# Sprint III native visual review

Applied the project `apple-ui`, `liquid-glass` and `macos-app-design` skills and the native review protocol to the host gallery and the packaged preflight first-boot frame. [Review protocol](../../../.agents/skills/NATIVE_REVIEW.md)

## Packaged preflight, 1280×800 framebuffer

Image SHA-256 `7d96ae56db3a9fbd136c091735bdccfd9b90c2f43c51a6e5121af60498ff9370`. First-boot frame SHA-256 `e461abf95f5f1d4738ffb3b2607804499a9d7f2b4b4c3dc10a63bc3c3cc1e747`.

- The calm opaque dock reads as one centered tray. Its five original glyphs share a baseline and approximately 52 px center spacing. The menu bar and first-run controls use the same near-white and ink palette. The central welcome window remains visually primary.
- The window caption and content heading both say “Welcome to neinOS.” Use a step-specific heading such as “Appearance.” Give the three scheme choices equal widths so the selected color communicates state clearly. Enrich the small appearance well with a labeled native component sample whose surface and foreground visibly change.
- Keep the first-run continuation visible when the 1280×800 framebuffer is scaled to 150%. The photographed welcome window is about 604 px high. A 150% 1280×800 output has only about 533 logical px available before the menu bar. A responsive scroll area and fixed reachable footer need separate verification. At 100% the photographed footer fits.
- The visible first-run panel accurately identifies Solid on this compositor. The photographed bar, tray and welcome window disclose or use an opaque profile. Compositor Frost and Liquid need moving-backdrop evidence from their own renderer path. Icon actions, menu service behavior and multi-window focus need an interactive pass for the exact release disk.

## Gallery and material specimens

Real labwc/pixman at 1440×900 framebuffer. All 11 state checks passed at each Qt device ratio of 1.0, 1.25 and 1.5. Captures had readable targets, a reachable footer and a truthful Solid label. The Qt 6.8.3 client issued one stale-DPR warning at each fractional setting. Its subsequent ratio reports and native frames used the selected scale. The development gallery uses the packaged n/9 icon name in its window header.

Qt 6.8.3 executed the two app-local shader modes on Mesa 25.0.7 OpenGL with llvmpipe. A 74×52 px crop inside the sample face and clear of captions changed at every pixel between the Frost and Liquid captures. The controls remained legible. The dark-mode `ComboBox` indicator has weaker contrast than the text, and a lingering pointer can open its tooltip over a review capture. Use the shared contrast-aware chevron and move the pointer aside when capturing. Shader evidence covers the gallery’s own texture, and the Wayland gallery reports Solid under pixman.

| Capture | SHA-256 |
| --- | --- |
| Native Wayland 100% | `a6ffbc4a5d630c2016a7ddf7686e9590f80e9ec222ce6275513117961dcc7b38` |
| Native Wayland 125% | `d01e82b82f82c318c0ef3473800c9c8443db31f8f65172d115ea9502eb0a70b1` |
| Native Wayland 150% | `e6553a2ae029649ed45f4b5e300bb568ec33055abd334bfad00732828443dbf3` |
| OpenGL Frost study | `f51b084e785d2294f92df35300c6ec23e8db880d011647e55571c81f38d41f30` |
| OpenGL Liquid study | `c15871722c4a6031226cf4bacc414f18d797e03294e2001f4d4a018396beca8d` |
