# Independent menu-bar repaint investigation

Source `2b7e23c31c6355dd1029aae001ed639847adc4d8`. The review applied the repository's Apple UI, Liquid Glass and macOS app design skills. It checked the Solid menu-bar background through focus and display-scale changes.

## Packaged ARM64 captures

The candidate 2 guest produced the frames below at 1280×800 and 125%. Pixel counts cover x=245–355 and y=0–42, a 4,773-pixel region over the active application label. For frames with matching raw QMP PPMs, the PNG and PPM crops agree pixel for pixel.

| Frame | Solid `#242B31` pixels | Black `#000000` pixels | Observation |
| --- | ---: | ---: | --- |
| `04-desktop-dark-125.png` | 4,773 | 0 | Settled Solid bar |
| `06-intelligence-open.png` | 473 | 0 | Wallpaper appears through the label area |
| `08-dark-model-picker.png` | 368 | 3,761 | Black region interleaved with intact panel and exposed wallpaper |
| `11-command-editor-first-frame.png` | 4,177 | 0 | Restored background and visible label |

For frame 06 every pixel in x=256–354 and y=0–29 matched the repository wallpaper resized to the guest output within four values per RGB channel. The mean absolute channel error ranged from 1.12 to 1.20. Frame 08's black pixels span x=256–355 and y=0–42. Candidate 1 shows partial runs ending at x=255 or x=319 and y=15 or y=31, consistent with some block-aligned edges. Other boundaries followed the app label's geometry. The recurrence across two packaged candidates leaves this visual defect open.

## Isolated native comparison

The exact GTK shell ran from the candidate 2 source in labwc 0.8.3 with Pixman and a private Wayland runtime. The host was x86-64. Four real Wayland windows used app IDs recognized by the shell for Terminal, Intelligence, Workflows and Settings. `wlrctl` verified each requested focus. The capture records cover the changing label and the Solid surface around it.

| Sweep | Output | Focus changes | Frames | Frames with black or wallpaper-colored fill in the label region |
| --- | --- | ---: | ---: | ---: |
| Fixed scale | 1280×800 at 125% | 8 | 128 | 0 |
| Live scale changes | 1280×800 across 100%, 125% and 150% | 8 | 128 | 0 |

This setup differs from the packaged guest in output backend and capture path. The evidence leaves the origin unresolved between client paint, compositor damage and virtual scanout. A simultaneous guest compositor capture and QMP framebuffer capture at the next recurrence can distinguish the last two stages. The review made no source changes.
