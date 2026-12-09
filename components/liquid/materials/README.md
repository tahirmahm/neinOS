# Compositor material compatibility

The reference desktop uses labwc and Solid. The GTK Wayland panels and Qt Quick surfaces share the design system. Their fills do not sample pixels under their windows. The Appearance panel can present Auto and Solid, and explain why Frost and Liquid cannot be selected. A saved Delta material selection stays visible as a requested preference while the effective profile is Solid.

`neinos-materials` emits one JSON object. `requested` comes from `neinos-shell/settings.json`. `selected` and `active` contain the usable profile. Each value in `profiles` has an `available` boolean and a user-facing `reason`. If `wayland-info` is installed, a bounded registry query reports the names of recognized blur globals in `blur_protocols`. No advertised global enables an effect by itself. `compositor` and `renderer` identify explicit session configuration hints. `gles2` or `vulkan` alone provides no evidence of hardware acceleration.

## Candidate comparison

| Candidate | Real effect path | Sprint III consequence |
| --- | --- | --- |
| labwc 0.8.3 | Software Pixman or the wlroots renderer. The reference does not provide a compositor backdrop adapter for the panels and applications. | Existing persistent desktop, layer-shell behavior, window controls and low-overhead fallback. Select Solid. |
| SwayFX 0.6.1 | Compositor blur and clipping controls target layer-shell namespaces and ordinary windows. The panel namespaces `neinos-dock` and `neinos-panel` are suitable narrow effect targets. No verified distortion path. | A possible Frost experiment. The target would need a maintained build, stack-to-tiling behavior review, packaged VM compatibility and measured rendering cost. |
| Wayfire 0.9.0 | Compositor blur plugin with configurable Kawase passes and alpha handling. Debian's metadata lists it on ARM64. | Verify blur on the intended transparent panels, workspace mechanics, decoration behavior and software fallback before switching. |
| KWin 6.3.6 alone | The KWin blur protocol permits clients to request blur regions. Application support requires a protocol adapter and compositor effect. Optical displacement would require an additional verified effect. | Debian packages the compositor separately. Package closure and timing tests would be needed. Qt application integration and GTK layer integration are separate costs. |

The signed Debian 13 ARM64 reference snapshot lists the compressed labwc package at 248,456 bytes, Wayfire at 1,732,724 bytes, and KWin Wayland at 431,136 bytes. These are individual archives. KWin adds many framework libraries and `libkwin6`. Package sizes here provide no estimate of install closure, responsiveness or idle memory. SwayFX was absent from that package index. [Debian snapshot](https://snapshot.debian.org/archive/debian/20261208T155000Z/) · [SwayFX configuration](https://github.com/wlrfx/swayfx/blob/0.6.1/sway/sway.5.scd) · [Wayfire blur controls](https://github.com/WayfireWM/wayfire/blob/v0.9.0/metadata/blur.xml) · [KWin blur protocol](https://wayland.app/protocols/kde-blur)

## Verification

Run `python3 -m unittest discover -s components/liquid/materials`. The tests cover the Solid fallback, preference preservation, protocol reporting without false activation, and a timed-out Wayland query.

A disposable x86-64 labwc 0.8.3 session ran at 1280×800 using the headless backend and Pixman. The real registry contained 45 globals, including layer-shell and the workspace manager. It exposed neither recognized backdrop-blur global. The probe selected Solid. A separate GLES2 startup with software rendering allowed failed because this host has no DRM file descriptor. This tests the local host and provides no Apple Silicon result. [Registry and fallback output](evidence/labwc-headless.txt)

An accelerated candidate needs real compositor evidence on the target display. Use the same high-contrast shapes and panel geometry in three modes. Compare backdrop color bands, edge clipping and displacement from the actual desktop. Collect idle and interaction response for each mode and move one window behind a bounded panel region. The design gallery may show application-owned specimens with an explicit label. Leave unavailable profiles disabled until the compositor, client path and fallback are verified. No background screen capture is required.
