# Wayfire on Debian 13 ARM64

Stock Wayfire 0.9.0 gives matched shell surfaces an actual blurred backdrop. An optional private build adds a maximum five-output-pixel inward sample shift near the edge. It operates on Wayfire's already blurred damage texture before blending the client's pixels. Alpha, tint, text, highlights and the final rounded silhouette remain the client's responsibility. No screen capture process runs to produce the effect. The `grim` captures here are test instruments.

## Package the tested stack

The reference disk supplies wlroots 0.18.2, Mesa and the remaining system libraries. `arm64-packages.sha256` pins the three Wayfire archives and the desktop packages from the Debian Trixie ARM64 Packages index, under the archive-keyring-verified `InRelease` dated 21 November 2026. The list also pins the swaylock screen locker and the native Tumbler thumbnail service with its dependencies. Keep the vendor package notices installed by dpkg. The recovery experiment also used `seatd`, `grim` and `mesa-utils` for setup and diagnostics.

```sh
python3 stage.py "$stage" --debs "$archive_cache"
# Optionally stage the exact calibrated private ARM64 build as well.
python3 stage.py "$stage" --debs "$archive_cache" --private-base "$build/libwayfire-blur-base.so"
```

With `--debs` omitted the hook downloads each pinned archive from Debian. It writes the archives to `packages/` and verifies each before promotion. The guest image builder must install these files through `dpkg -i`. The hook also stages `/usr/share/neinos-kern/wayfire-materials.json`. The private variant includes its MIT notice, change patch and additional metadata at `/usr/share/wayfire/metadata/neinos-optics.xml`. The stock system library remains independently selectable.

Build the private variant against the Trixie `wayfire-dev=0.9.0-5` ABI and its headers. Source the six pinned inputs from Wayfire tag `v0.9.0` or the matching Debian `wayfire_0.9.0.orig.tar.gz` (SHA-256 `233fa0cf1c967a48d40a075ea7e34132e80ad30c2aef5e306c4466be1e585acb`). `build-refractor.sh` verifies each input and refuses source drift. It compiles the five blur implementation files and installs one private library and its notice. The signed, unmodified `libblur.so` still performs scene traversal, damage propagation, clipping and selection. External third-party plugins deriving from the private blur base have no compatibility guarantee.

```sh
./build-refractor.sh /path/to/clean/wayfire-0.9.0 /path/to/build
```

The calibrated binary was cross-compiled on Debian 13 with `aarch64-linux-gnu-g++` 14.2.0-19cross1. `CXX` can select an executable compiler wrapper and `WAYFIRE_INCLUDE_ROOT` can select the extracted target `/usr/include`. Keep an alternate compiler build in a test session until it passes the same on/off capture checks. The calibrated private library SHA-256 is `ef136117b845854455760387d23823937b154b0045cbae3a2454f4d383393dab`. Resolve it from `/usr/lib/neinos/wayfire/refraction` for the optional Wayfire session. Avoid replacing `/usr/lib/aarch64-linux-gnu/libwayfire-blur-base.so`.

The stock blur match is restricted to `neinos-panel`, `neinos-dock`, `org.neinos.Searchlight` and `org.neinos.ControlCentre`. The Wayfire layer-shell implementation maps a surface's namespace to its app ID. The private library reads the typed boolean `neinos-optics/refraction`. It defaults to false and disables the displacement if metadata is absent. `wayfire/set-config-options` changes it live, issues damage, and `wayfire/get-config-option` returns its actual value. Check the live active Wayfire PID's `libblur.so` and base library against the calibration manifest as well as `core/plugins` and `blur/blur_by_default` before reporting capability. User-forced Solid requires opaque client fills and blur disabled. The stock, software-safe labwc session remains available for recovery.

[Wayfire upstream source and licence](https://github.com/WayfireWM/wayfire/tree/15065ca1a2e3a596db3dbcba64823c5dee90f191) · [Debian Wayfire source](https://sources.debian.org/src/wayfire/0.9.0-5/)

## Stack selection

The rewritten Cutefish desktop is a separate C++/Skia shell, compositor and native toolkit. At upstream revision `5589a98d0ef9ddb60e06725760a711a71bdf5ab7`, its build guide requires Debian 13-era libraries, EGL/OpenGL ES 2 and KMS, a virgl-capable 3D device in a VM, systemd-logind and a multi-project source build including Skia. Its documented blur is compositor-owned, while the client supplies tint. That makes Cutefish technically plausible on this 3D test guest. A full desktop rebuild, retheme and functional integration would require separate evidence. It does not solve the non-3D fallback. Wayfire supplies an already packaged ARM64 compositor with narrowly scoped, measurable effects on the same GTK/Qt clients. Earlier KWin displacement was X11-only. The archived Hyprland pairing and Wayfire application-owned texture trial did not produce this ARM64 DRM evidence. No physical M1 result follows from these trials.

[Cutefish build requirements](https://github.com/cutefishos/cutefish/blob/5589a98d0ef9ddb60e06725760a711a71bdf5ab7/docs/building.md) · [Cutefish compositor architecture](https://github.com/cutefishos/cutefish/blob/5589a98d0ef9ddb60e06725760a711a71bdf5ab7/docs/architecture.md)

[ARM64 test instructions, captured frames and measurements](qa/README.md)

The desktop's lock action uses the separately pinned Debian `swaylock=1.8.2-1` package (28,644 bytes). The stock compositor closure above excludes this optional user-facing function. Debian's PAM configuration and package notice are installed by dpkg.
