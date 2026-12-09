---
name: liquid-glass
description: Engineer and verify genuine native Liquid, Frost and Solid surfaces for neinOS, with accurate boundaries around backdrop ownership, performance, and fallback.
license: MIT
---

# Material behavior in nein Liquid

Read `DESIGN_SYSTEM.md` and the current compositor capability contract. Use an optical surface on a floating task control or navigation layer when its renderer supports the effect. Keep settings content, document paragraphs, data rows and work areas calm and legible on a solid substrate. [Apple materials guidance](https://developer.apple.com/design/human-interface-guidelines/materials)

## Choose an honest rendering path

- For desktop chrome, identify the compositor, renderer, available protocol and who owns the pixel buffer. Sample the already-composited authorized backdrop inside the compositor, bounded by the surface's damage and clip. Application code may sample an explicitly app-owned image. Do not collect desktop frames to impersonate compositor glass.
- Expose Liquid only for a path with real background sampling, blur, displacement near the curved edge, a restrained highlight, stable contrast and correct shape clipping. Expose Frost for real blur without the optical displacement. Solid uses an intentional opaque surface, the same hierarchy and geometry, and a quiet rim. Capability names must describe the active result.
- Use the same continuous-corner silhouette for mask, rim and interaction boundary at each scale. Evaluate the appearance of joins and nesting. Keep false depth from layers of translucent cards out of content. If sampled contrast fluctuates, adapt foreground or increase the scrim and preserve readable labels and focus. Respect the user's motion and transparency settings and recover to Solid when the renderer cannot draw the effect.
- Use static textures for static content, bounded kernel work, and damage-triggered updates. Test low-memory and software fallbacks without continuously animating controls. Keep compositor activation independent of optional AI processes.

## Check the implementation

Capture the same native control over an aligned high-contrast grid, a pale scene and a dark scene. Move an independent window behind compositor glass. On Frost, check that edges of the real buffer visibly soften. On Liquid, check that lines visibly bend at the outer region while controls stay readable and clipped to the correct curve. On Solid, sample pixels in the opaque face as the background moves. Repeat in software rendering, at supported fractional scales, and with reduced motion. Record the test and any mismatches.

Gallery shaders are an application-local study. Label them as such. A gallery snapshot establishes its own texture sampling only. A window drawn by QML, GTK or another toolkit needs separate compositor evidence before the desktop mode is marked verified. Use the [native review procedure](../NATIVE_REVIEW.md).

[Research sources and licensing](../SOURCE_AUDIT.md)
