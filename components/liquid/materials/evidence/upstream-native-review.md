# Independent native and compositor review

I used the repository's Apple UI, Liquid Glass and macOS app design skills and its native review procedure. The reviewed system screenshots are from the ARM64 preflight disk with SHA-256 `7d96ae56db3a9fbd136c091735bdccfd9b90c2f43c51a6e5121af60498ff9370`. That run used QEMU TCG, `virtio-gpu-pci`, and `-display none`. The screenshots provide visual evidence from that guest. Keyboard parity, interaction reliability and the founder's GPU remain separate checks.

## Checked upstream sources

All six local bare repository heads matched ADR 0003's pinned commits. Inspection used Git object reads and the signed Debian 13 ARM64 package index.

| Source | Independent observation |
| --- | --- |
| HyprGlass `5800533c` | `GlassRenderer` samples bounded regions of the compositor's OpenGL framebuffer using `glBlitFramebuffer`. `GlassLayerPassElement` requests live blur only when it needs a fresh sample. `hyprpm.toml` names exact Hyprland/plugin commit pairs, including the 0.57.2 line. A candidate needs that compositor ABI and a functioning OpenGL path. [Source](https://github.com/hyprnux/hyprglass/blob/5800533c964d9ad0c54f2111ecd9f859cfc6321c/src/GlassRenderer.cpp) |
| KWin Glass `a589608d` | The effect uses KWin's blur regions and its own shaders. `CMakeLists.txt` rejects KWin earlier than 6.4. The signed target index provides KWin 6.3.6. Qt 6.8 meets the effect's stated Qt minimum; the KWin ABI blocks this package. [Source](https://github.com/4v3ngR/kwin-effects-glass/blob/a589608d036b3742b3cbae1632428419ededadb3/CMakeLists.txt) |
| liquid-rust `e5558cea` | The application passes the content texture, a caller-defined damage flag and a target texture. The renderer reuses a bounded blur pyramid. The crate pins wgpu 30.0.1 and requires Rust 1.99. It can inform app-local or compositor-owned rendering when the caller provides that texture. [Source](https://github.com/al1h3n/liquid-rust/blob/e5558cea5c52d5c73ab4a3e01056868ab4a0d1f4/src/renderer.rs) |
| Quickshell `9b0f339b` | `BackgroundEffect` sets a blur region through `ext-background-effect-v1`. The labwc registry record lacks the required manager. [Source](https://github.com/quickshell-mirror/quickshell/blob/9b0f339b19057f4731bf3b48293307d7ef241671/src/wayland/background_effect/qml.hpp) |
| MacShell `a4144b3d` | The shell depends on a Hyprland 0.55+ and Quickshell 0.3.x environment. The glass UI and per-window previews consume screencopy feeds. Borrow interaction patterns while keeping the current Wayland trust boundary. [Source](https://github.com/0-ss/MacShell/blob/a4144b3db29f9c075545524efc268e6f66e77ba5/MacShell/GlassCapture.qml) |
| Liquid Glass Dock QML `b9bd9630` | The demo reads the full screen with `QScreen::grabWindow(0)` and uses Windows capture exclusion. Its easing and device pixel scale are independent of that capture mechanism. [Source](https://github.com/Ss168638/Liquid-Glass-Dock-QML/blob/b9bd9630b59c973861d3bd6a4d7759deff81dc88/main.cpp) |

Keep the labwc and Solid composition for this sprint. HyprGlass and KWin Glass are genuine compositor implementations in their own environments. The signed target packages and observed graphics paths give no basis for migrating this disk. A future comparison needs an ABI-matched compositor build, an actual accelerated target, verified rendering under a moving independent window, and input, scale and idle measurements alongside fallback behavior. The registry evidence is independent of the compositor preferences. [labwc evidence](labwc-headless.txt)

## Host-only rendering check

Using `EGL_PLATFORM=surfaceless` and `LIBGL_ALWAYS_SOFTWARE=1`, a local EGL 1.5 OpenGL context rendered into an application-owned 4×4 pbuffer. It returned the expected RGBA `[255, 0, 0, 255]` after a red clear. The driver reported `llvmpipe (LLVM 19.1.7, 256 bits)` and `4.5 (Compatibility Profile) Mesa 25.0.7-2+deb13u1`. The test read only its own buffer. The same host could not start the headless wlroots GLES2 compositor because its DRM file descriptor was unavailable. The design gallery's separate shader test samples its own material pattern. [Gallery review](../../design/REVIEW.md)

## Preflight native observations

- At 125%, the Control Centre is right anchored and its rounded face, inset dividers and generous sound range make a clear task hierarchy. The captured status identifies Solid. A 390×130 px quiet region of the face at `(850, 490)` had 50,700 identical `#242B31` pixels. This confirms the opaque face in that frame. Blank glyph buttons reduced discoverability, and the launcher tooltip covered part of the panel heading. Foundation verified that `libqsvg.so` was absent in this image and pinned the signed Qt SVG plugin for the next one in `3c4687e`. Recheck every restored QML pictogram and dismiss the launcher tooltip in the open state.
- At 125%, the onboarding pane's Back target was partly covered by the dock, despite its next action remaining legible. Retest the constrained native window in Settings commit `2958262` on the next packaged image. Check focus reachability when scaled and page-height changes independently.
- The light onboarding frame uses a readable type hierarchy and exposes a plain live appearance preview. The opaque dock and five original pictograms are optically consistent in both observed schemes. Dock context, running markers and hover labels require separate action evidence.

| Preflight frame | SHA-256 |
| --- | --- |
| `preflight-control-settled.png` | `d7adc07005e9b0aa939e952e841fd4bc8013cf17102e9e97a184a12bfabaac79` |
| `preflight-desktop-125.png` | `e36ad7bcddaeb68e5377144a643ad8dfc58bbc6b8020434b7661ccb9aab9474b` |
| `preflight-dark.png` | `ef755a8daa6ee22f273829b823514b9921db787e13d89cb0671e329005095483` |
