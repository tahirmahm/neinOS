# KWin 6.3 compositor material trial

This trial adds the Snell sampling function from KWin Effects Glass to the final pass of the stock KWin backdrop blur. It retains KWin's damage tracking, compositor-owned texture and client-provided clipping region. The test pane supplies translucent color and its own edge highlight. The compositor performs both backdrop blur and optical displacement.

## Native evidence

The recorded session used Debian 13 AMD64, KWin X11 `4:6.3.6-1+deb13u1`, Xvfb at 1280×800 and Mesa llvmpipe `25.0.7-2+deb13u1` with OpenGL 4.5 Compatibility. The tested plugin was loaded into the running KWin process. Separate, simultaneous X11 client windows produced an independent high-contrast backdrop and a 480×228 alpha pane. The pane used the same opacity and rounded blur region in every capture. The KWin BlurStrength was 3 and NoiseStrength was 0. Only one effect was loaded at a time.

| Capture | Compositor behavior | Compositor PSS | Compositor RSS |
| --- | --- | ---: | ---: |
| [Effect off](evidence/effect-off.png) | Neither effect loaded | 108,693 KiB | 154,448 KiB |
| [Frost](evidence/frost.png) | Stock KWin backdrop blur | 108,953 KiB | 154,708 KiB |
| [Liquid trial](evidence/liquid-trial.png) | Blur and edge-local refraction | 109,537 KiB | 155,292 KiB |

The `Pss` and `Rss` values are individual post-capture readings from `/proc/<kwin-pid>/smaps_rollup` in the same process. This sample measures the compositor alone in the test scene. It supplies no desktop-wide memory, latency or animation measurement.

At row 292, the independent gold line shifts approximately 19 pixels right from Frost to Liquid. At row 507 it shifts approximately 19 pixels left. Its center stays in place at row 321. The 914,560 pixels outside the pane are identical in all three images. The comparison uses a channel projection that suppresses the blue stripes and estimates the gold line's horizontal center of mass. [Checksums](evidence/SHA256SUMS) and [measurement output](evidence/measurement.txt) are included.

The separately launched KWin Wayland session on this AMD64 host reported QPainter and exposed `zwlr_layer_shell_v1` v5. It did not expose the KDE blur interface. KWin's nested OpenGL backends require a DRM render device or a DRM-backed parent, which the host's nested display could not provide. ARM64, UTM, VirtIO GPU performance, and production geometry and scaling are unverified by this experiment. Keep the port out of release packaging pending native Wayland verification and founder approval.

## Source and build

- [KWin 6.3.6](https://invent.kde.org/plasma/kwin/-/commit/b8de4329447824b1b1e7a36b3a57acfd069f1423) at `b8de4329447824b1b1e7a36b3a57acfd069f1423` supplies GPL-2.0-or-later stock blur code. The running binary and development headers came from the signed Debian 13 archive.
- [4v3ngR/KWin Effects Glass](https://github.com/4v3ngR/kwin-effects-glass/tree/a589608d036b3742b3cbae1632428419ededadb3) at `a589608d036b3742b3cbae1632428419ededadb3` supplies the GPL-3.0 Snell sampler. Its `src/shaders/snells-glass.glsl` is read at the pinned revision. The full donor depends on newer KWin APIs. This compatibility port uses the sampler with 6.3.6's stock blur pipeline.
- `prepare-port.py` keeps the stock source notices and copies upstream GPL license texts into the generated source. Distributions of a compiled effect must include the corresponding combined source and GPL-3.0 terms. The experimental X11 probe and capture-measurement script are MIT.

The test built from an isolated root containing Debian 13 packages authenticated against the signed `20261208T155000Z` snapshot. Local build dependencies include a C++20 compiler, `kwin-dev`, `libkdecorations3-dev`, `libkf6config-dev`, `libkf6coreaddons-dev`, `qt6-base-dev`, `libepoxy-dev` and the XCB development headers pulled by the KWin SDK. Use those matching headers and libraries. Pass `/` as `LOCAL_DEBIAN_ROOT` for native Debian 13 installations with these dependencies installed.

```bash
python3 prepare-port.py "$STOCK_KWIN_CHECKOUT" "$PINNED_GLASS_REPOSITORY" "$NEW_SOURCE"
bash build-port.sh "$LOCAL_DEBIAN_ROOT" "$NEW_SOURCE" \
  "$TRIAL_PLUGINS/kwin/effects/plugins/nein-kwin-glass.so"
cc -std=c11 -O2 -Wall -Wextra -Werror x11-effect-probe.c -lXrender -lX11 -lm -o effect-probe
```

## Test protocol

Use a private `dbus-run-session`, distinct XDG runtime/config directories and a local authenticated Xvfb display with a 1280×800×24 screen. Add the custom plugin root to `QT_PLUGIN_PATH`. Start `kwin_x11` with `KWIN_COMPOSE=O2`, `QT_QPA_PLATFORM=xcb`, `NEINOS_TRIAL_REFRACTION=1`, `LIBGL_ALWAYS_SOFTWARE=1`, `GALLIUM_DRIVER=llvmpipe` and `LP_NUM_THREADS=2`. Use `kwinrc` values `BlurStrength=3` and `NoiseStrength=0` under `[Effect-blur]`. Use `gdbus` against destination `org.kde.KWin`, object `/KWin`, method `org.kde.KWin.supportInformation` to confirm OpenGL and the selected renderer.

Launch `effect-probe backdrop` and `effect-probe panel` as separate processes. Pass the printed panel ID to `effect-probe region PANEL_WINDOW_ID`. On `org.kde.KWin`, object `/Effects`, use `org.kde.kwin.Effects.unloadEffect` to disable both `blur` and `nein-kwin-glass` for the first capture. Load and reconfigure `blur` for Frost, then unload it, load `nein-kwin-glass` and reconfigure that effect for Liquid. Reconfiguration invalidates the region and ensures the effect is visible before a capture. Capture the full display with `import -window root`. Run `python3 measure-capture.py CAPTURE_DIRECTORY` with Pillow installed. Capture is a test instrument and the optical shader samples KWin's own render target directly.

For native Qt shells, use [`KWindowEffects::isEffectAvailable(BlurBehind)` and `KWindowEffects::enableBlurBehind(window, enabled, region)`](https://api.kde.org/kwindoweffects.html) with the actual panel region. The KF6 bridge selects the KDE Wayland protocol or its X11 property according to the active client backend. Use an opaque fallback whenever the selected compositor does not advertise blur. The lens trial uses a fixed edge profile and still needs verification with the production shell's continuous corner geometry and display scaling.
