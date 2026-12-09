# Material implementation trials

## Native optical probe

The probe renders an owned 960×600 input texture using surfaceless EGL and OpenGL ES 3. It ports the 13-tap downsample, superellipse distance field, bevel profile and Snell offset from liquid-rust `e5558cea5c52d5c73ab4a3e01056868ab4a0d1f4`. Two reusable blur levels feed a bounded, single-surface blend. This app-local result measures shader behavior and its input is supplied entirely by the test. [Pinned upstream](https://github.com/al1h3n/liquid-rust/tree/e5558cea5c52d5c73ab4a3e01056868ab4a0d1f4) · [MIT notice](LICENSE.liquid-rust)

From this directory, build with the Debian `libegl-dev` and `libgles-dev` headers and the EGL and GLES libraries. Use the same software-rendering settings for a comparable run:

```sh
mkdir -p /tmp/neinos-material-frames
cc -std=c17 -O2 -Wall -Wextra -Wpedantic -Werror probe.c -lEGL -lGLESv2 -o /tmp/neinos-material-frames/probe
LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=2 /tmp/neinos-material-frames/probe "$PWD" /tmp/neinos-material-frames
python3 measure-probe.py /tmp/neinos-material-frames
```

Measured on x86-64, Mesa 25.0.7 with llvmpipe and LLVM 19.1.7, OpenGL ES 3.2. The center plateau and contrast edge share one optical tint. The diagnostic near the right bevel uses the same fixed intensity threshold in Frost and Liquid. The true pixel range in PPM output is sampled before any resizing.

| Observation | Result |
| --- | ---: |
| Center edge 10–90% transition width in the source | 0.800 px |
| Center edge 10–90% transition width in Frost | 7.509 px |
| Near-bevel line midpoint in Frost | 729.500 px |
| Near-bevel line midpoint in Liquid | 731.250 px |
| Measured displacement | 1.750 px |
| Corner mask and far exterior samples | Equal to source |
| First two-level pyramid, including driver warmup | 145.878 ms |
| Source draw + GPU finish, mean of 24 draws | 1.928 ms |
| Frost draw + GPU finish, mean of 24 draws | 8.420 ms |
| Liquid draw + GPU finish, mean of 24 draws | 7.940 ms |

These are synchronized offscreen draw timings. Compositor presentation, damage integration and hardware performance require separate measurements.

## Wayfire native startup and layer route

Wayfire `0.9.0-5` and its wlroots `0.18.2-3` dependency were downloaded from the signed Debian Trixie snapshot `20261208T155000Z` and unpacked into a private prefix. The upstream implementation reviewed was `15065ca1a2e3a596db3dbcba64823c5dee90f191`. The package provenance and stock blur plugin license are retained in the Debian package. [Wayfire release source](https://github.com/WayfireWM/wayfire/tree/15065ca1a2e3a596db3dbcba64823c5dee90f191) · [Debian source](https://sources.debian.org/src/wayfire/0.9.0-5/)

The actual executable reached backend startup in two isolated runs. The headless backend exited with status `1` at `Failed to get DRM file descriptor`. The X11 backend inside a private Xvfb server reported unavailable DRI3 and exited with the same DRM message and status. Both runs set `WLR_RENDERER_ALLOW_SOFTWARE=1`. This Cloud host has no `/dev/dri`; Wayfire's startup requires a DRM descriptor and initializes GLES2 before loading the effect. No Wayfire compositor frame or compositor timing was available for this host.

The verified source maps a normal `zwlr_layer_shell_v1` surface's namespace to its Wayfire app ID before delivering the view-mapped signal. Stock `blur` matches that signal and attaches a scene transformer. Its first-pass framebuffer copy samples the composed content below the matching view. It scales blur coverage by the client's surface alpha, including zero coverage in its transparent exterior. A test surface with namespace `neinos.dock` can request standard layer shell and match a compositor-owned rule:

```ini
[core]
plugins = blur

[blur]
blur_by_default = app_id is "neinos.dock"
method = kawase
```

The rule path and sampling source were confirmed by inspection. A DRM-capable run is required to exercise them. The stock compositor shader offers Frost blur with coverage and saturation control. It does not expose a refractive mode. Integrating a refractive bevel would require the compositor blend stage to sample from both its actual backdrop texture and a shape-aware mask. The app-local probe establishes the kernel, clipping and visible shift independently of that integration.
