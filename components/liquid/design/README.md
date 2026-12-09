# Native nein Liquid components

Import `../design` as `Liquid` from a neighboring Sprint III Qt Quick application. Shared colors, geometry and timing are in `Liquid.Tokens`. The sibling `tokens.json` exposes the same neutral palette and dimensions to native shell adapters. The SVG files use `-dark` for ink and `-light` for off-white.

`Panel` accepts default children in its padded content item. `ActionButton` and `IconButton` expose `available` and `busy` together so an active operation disables repeat activation. `ControlRow` accepts an accessory component through `control`. `StatusLine` presents an informative status, success, warning, error or busy state. A Qt Quick theme can use `Liquid.Tokens.scheme`, `.material` and `.reducedMotion` to reflect the same user preferences as the desktop.

Panel geometry uses tangent-matched quartic corner specimens drawn with the native Qt Quick shape renderer. Panels have opaque surfaces by default. Compositor material negotiation belongs to the compositor adapter.

`wallpaper.jpg` is the original generated alpine artwork made for Sprint III. The packaged JPEG retains its 16:10 composition. The reference boards guided only its palette and atmosphere. The original Delta ridge remains available independently.

## Run the gallery

Run `python3 components/liquid/design/launch.py` with PySide6 and Qt Quick Controls. Installed desktops can open `neinos-gallery`. Gallery controls preview application states and do not alter system settings. The software renderer offers Solid. The optional gallery shader samples only its own test pattern with a bounded blur for Frost and includes local displacement and a rim for Liquid. This preview does not indicate whether the compositor can sample the desktop.

The committed `material.frag.qsb` comes from Qt 6.8.2 shader baker and the adjacent GLSL source. Rebuild it with `qsb --glsl '100es,120,150' --hlsl 50 --msl 12 -o material.frag.qsb material.frag`. The lightweight application keeps the sampler static between material and layout changes.

`tests/gallery_states.py` drives hover, press, focus, keyboard activation, disabled, busy, error, appearance and reduced motion in the native window. `tests/native_gallery.sh` needs labwc, swaybg, wlr-randr, wlrctl and grim on `PATH`. It records the output configuration, Qt device ratio, actual control states and headless Wayland compositor capture at three scales. `NEINOS_QT_PYTHON` can point at a PySide6 virtual environment.
