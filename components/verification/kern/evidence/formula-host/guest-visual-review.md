# First sealed candidate desktop review

The independent reviewer inspected full QMP framebuffer captures from the sealed 0.8B candidate. The captured machine used a writable child of image SHA-256 `d8169be5e2b52eac30ace2e4672dad0dd79037fb058f18ef16b5b98747625b08`, an emulated 4-vCPU ARM64 CPU, 4096 MiB RAM, EFI, virtio-gpu and no network device. These 1280×800 guest frames were compared at matching aspect ratio with original 07 and 08. The supplied 06 wallpaper is intentional.

| Native state | QMP capture | SHA-256 |
| --- | --- | --- |
| First desktop | first-desktop.png | `2a41d6e545631dc850cf15064bbd8175da71786c8bdc8f89a853c8add0bf5685` |
| Searchlight over first-run Setup | first-home-2.png | `3a9b88a289d4ae82a41a8bbae510f01f8c254252c12698af426c8454ad4a630a` |
| Active generation over Setup | harvest-generating2.png | `f5ee9434f6e9e96d8b11c47f77eaa60ecb0bcdd2d5a27a9e3374244ed19b53e4` |

The idle guest displays the supplied monochrome landscape, narrow top bar, and centered floating dock with seven items and the central n/9 glyph. The command surface has the three expected routes and legible foreground captions. Setup's underlying window title and buttons remain readable through Searchlight, giving the appearance of duplicate controls. The effect persists while Searchlight is generating. Original 08 has a continuous, visually quiet backdrop and clearly distinguishable actions. This guest build needs another visual comparison after material changes. This review covers the recorded frames only. [Original file digests](desktop-pairs.json)
