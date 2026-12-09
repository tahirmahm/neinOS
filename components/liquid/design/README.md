# Native nein Liquid components

Import `../design` as `Liquid` from a neighboring Sprint III Qt Quick application. Shared colors, geometry and timing are in `Liquid.Tokens`. The sibling `tokens.json` exposes the same neutral palette and dimensions to native shell adapters. The SVG files use `-dark` for ink and `-light` for off-white.

`Panel` accepts default children in its padded content item. `ActionButton` and `IconButton` expose `available` and `busy` together so an active operation disables repeat activation. `ControlRow` accepts an accessory component through `control`. `StatusLine` presents an informative status, success, warning, error or busy state. A Qt Quick theme can use `Liquid.Tokens.scheme`, `.material` and `.reducedMotion` to reflect the same user preferences as the desktop.

Panel geometry uses tangent-matched quartic corner specimens drawn with the native Qt Quick shape renderer. Panels have opaque surfaces by default. Compositor material negotiation belongs to the compositor adapter.

`wallpaper.jpg` is the original generated alpine artwork made for Sprint III. The packaged JPEG retains its 16:10 composition. The reference boards guided only its palette and atmosphere. The original Delta ridge remains available independently.
