---
name: apple-ui
description: Review and implement calm, accessible native neinOS interfaces using the approved n/9 identity, original pictograms, and functional-layer hierarchy.
license: MIT
---

# Native neinOS interface design

Read `DESIGN_SYSTEM.md`, `contracts/sprint3.md`, and the applicable Sprint III acceptance requirements. Start with the actual task and one clear next action. Use Apple HIG for platform interaction principles and the founder-approved reference boards for neinOS identity. [Apple Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/)

## Build the screen

- Use the existing native Qt Quick or Wayland implementation. Use `Liquid.Tokens`, `Panel`, `ActionButton`, `IconButton`, `ControlRow` and `StatusLine` in Qt Quick. Use the same values and original assets in the desktop adapter. Present the n/9 mark, original pictograms, Inter and IBM Plex Mono with the project's licensed font fallbacks.
- Give the title, actionable controls, content, and status distinct visual weight. Keep the primary action easy to find. Reserve yellow for attention and approval. Use an icon or words with semantic color. Prefer readable spacing, an inset divider or a group label to extra cards.
- Pair each actionable row with a real service or an explicit capability state. Use short labels and put recovery at the point of failure. Keep technical detail available where useful. Record separate ordinary, busy, empty, offline and denied behavior.
- Design pointer and keyboard together. Verify clean hover, press, focus, selection, unavailable and loading states. Give symbolic buttons purposeful accessible names and report the current state or value. Preserve focus during normal updates and restore it after dismissing a panel.
- Use native timing tokens. Make animations communicate where a control came from or what changed. Reduced motion should preserve the outcome and immediately settle. Let idle surfaces rest.

## Audit the native result

1. Open the installed surface. Check hierarchy and information density before comparing individual components. Compare the dock, Control Centre, Settings and Intelligence side by side for the same text ramp, spacing, rule weight, control height and corner profile.
2. Exercise a real action by both pointer and keyboard. Record any dead button, ambiguous state, stale setting or missing service. Check errors with the daemon stopped or the capability unavailable when applicable.
3. Capture actual light and dark states at the supported 100%, 125% and 150% scales. Check narrow usable content, longer labels, tab order, contrast and focus visibility. Use another supported resolution if the minimum logical work area prevents a scale.
4. Identify the compositor, renderer, resolution, scale, executor and tested commit or image checksum. Separate gallery verification, packaged guest verification and personal founder acceptance. See the [native review procedure](../NATIVE_REVIEW.md).

[Research sources and licensing](../SOURCE_AUDIT.md)
