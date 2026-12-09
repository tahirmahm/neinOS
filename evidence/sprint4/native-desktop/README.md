# Optical Monochrome on labwc

These are native 16:10 framebuffer captures from a private x86-64 Debian 13 Wayland session. The desktop source is `a5db540`, with Searchlight at `ae9fb23`, GTK layer shell and Qt Quick. The renderer is Pixman. The default wallpaper bytes match original 06. Independent reviewers used the ten decoded founder originals for comparison. [Independent review](../../../components/verification/kern/visual-review-2.md) · [Measured source/reference pairs](../../../components/verification/kern/evidence/formula-host/desktop-pairs.json)

| Actual state | Reference | Observation |
| --- | --- | --- |
| [Idle](desktop.png) | 07-desktop-idle, 02-floating-dock-system | The native dock, menu and central n/9 sit over the supplied grayscale wallpaper. |
| [Searchlight](searchlight.png) | 08-desktop-searchlight | The panel width matches the reference proportion at 1440×900. The compositor centers it lower than the mockup. |
| [Files and Control Centre](files-control.png) | 10-desktop-files-and-controls, 09-desktop-control-centre | The live Thunar directory and virtual audio output are visible. Thunar retains its native toolbar and sidebar. The physical Wi-Fi, Bluetooth and brightness controls depend on available devices. |
| [Settings](settings.png) | 05-settings-and-files | Real system navigation and display/appearance bindings. |
| [Customize](control-customize.png) | 03-control-centre-system | Native module visibility and rearrangement. |
| [150% preview](settings-150-preview.png) | Display safety | At 1280×800 physical, the 853×533 logical display contained both Keep and Revert. Revert restored scale 1. This file records the host test. |

The virtual output slider changed the observed volume from 1.00 to 0.88 during a silent playback stream. Over a native black/white backing window, a Control Centre sample changed from RGB (207,207,209) to (245,245,247) in Translucent. Both backgrounds yielded (244,244,246) in Solid. These measurements establish composited alpha. Live refraction, installed-image testing and founder acceptance have separate gates.
