# Second independent review of the supervised ARM64 desktop

I inspected all ten original PNGs directly and checked every digest with `sha256sum -c SHA256SUMS` in the founder handoff. Boards 01–05 are 1448×1086 and wallpaper/compositions 06–10 are 1586×992. I compared the actual 1440×900 ARM64 Wayfire scenes to references 07–10 at matched display width. The comparison sheet had SHA-256 `9ef58c2a830ee13f2daf7dd39001c94a4a0e2a3f5b7f168035a15d81339063b7`. The sheet comes from the earlier supervised graphics-development guest. The accompanying sealed Core boot is a separate observation. [Source and capture digests](../arm64-optics/supervised-scenes.json)

| State | Findings |
| --- | --- |
| Idle | The right-hand alpine face and light foreground match approved wallpaper 06. Seven buttons form a centered tray with a prominent black n/9. The dock has visibly white buttons, closer spacing and less depth than 07. The upper strip is flatter, with fewer controls. |
| Searchlight | The search field, three labeled routes and dividers all fit. The panel is centered horizontally and close to the size and position in 08. Text remains readable. The edges and backdrop appear quieter than the reference. |
| Control Centre | Four connectivity/focus/appearance tiles and four bottom shortcuts fit in the upper-right pane. The panel reports unavailable network, Bluetooth and audio hardware. The corresponding absent sliders and smaller panel height distinguish this guest from 09. |
| Files and controls | The real Thunar listing and upper-right controls are visible together. The file window is narrower, has a conventional path bar, shows blue Desktop/Computer glyphs among the monochrome folders and lacks the prominent Documents heading/detail hierarchy of 10. The control panel reaches the file window's edge. |

The sheet demonstrates a functional native composition and leaves visible differences in Files and desktop chrome. A still frame cannot establish background motion or optical displacement. The independently measured development probe records those separately. Physical M1 performance and founder visual approval remain open. [Optical evidence](../arm64-optics/README.md)
