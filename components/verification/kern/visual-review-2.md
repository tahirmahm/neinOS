# Independent native visual review, first candidate

**Disposition: further implementation and recapture required.** Searchlight opened from Super+Space, displayed all three routes, and tracked changes in a real window underneath. The desktop missed the supplied default wallpaper, several layout targets and the required Liquid effect. These observations cover an x86-64 development session. Founder approval and ARM64 image inspection are pending.

## Sources and capture method

I reviewed all ten founder assets and the full directive in a separate review worktree and did no interface implementation. `sha256sum --check SHA256SUMS` passed all ten entries. Pillow decoded five 1448×1086 boards and five 1586×992 scenes. The master directive SHA-256 was `4b0d51d32faa276fe72ffd6d4c0ed1f4440f80cde15f5754a68ad013aaea209e`. The scene numbers below use the bundle filenames. Reference 06 is the authoritative wallpaper.

I launched a fresh private labwc session, selected a 1586×992 headless output with Pixman at scale 1, injected Super+Space through the virtual keyboard, queried the mapped toplevel and captured the compositor framebuffer. The real Searchlight launcher was on PATH. The logo turned active in the dock and the compositor identified `org.neinos.Searchlight: KERN Command`. Separate 1440×900 frames show Settings and Control Centre. The 1586×992 run intentionally matches the original mockup pixel size for measurements. UTM and exact 16:10 multi-scale comparisons remain release gates.

The Searchlight source was `8eaa58efa4b98380750752cb88ecf9c89768c9f2`. The desktop snapshot contained uncommitted changes over `4ff9662c5e13febfe5dc2425ea705dacacb8798e`. The staged `desktop.py`, `shell.py` and `settings/System.qml` SHA-256 values were respectively `62f78b33d53d7fc9012a6479fa23d4ea8142660ec96997a7a6f01632230dc75b`, `770338b84f4b92de549c30defedecfbfb3f1bc3e27c03d3e15f90949f3c45060` and `b853becacf720feca94853b2aa186a97bd7bd78628ef479b8de422c349dcddfd`.

## Visual and functional findings

| State and founder reference | Observation |
| --- | --- |
| Idle, 07-desktop-idle and 02-floating-dock-system | One narrow top bar, centered seven-item dock, running dot and outlined icons preserve the clean desktop. At 1586 px the tray is about 406 px wide. The composed original is about 746 px. Individual 48 px targets correspond to the board's medium size. The n/9 did not enlarge to the prominence shown in the composed scene. The warm Sprint III wallpaper must be replaced with 06-default-wallpaper. |
| Searchlight, 08-desktop-searchlight and 04-searchlight-kern-command | At identical framebuffer size the native panel measures 680×376 at (453,278). The original is about 850×468 at (368,158). Both are horizontally centered. The native panel center is about 74 px lower. The field begins 70 px below the panel top. Row labels and captions are legible, with separators clear of the captions. This capture retains KERN Command as the sole visible product name. The directive specifies the user-facing name Searchlight. |
| Control Centre, 09-desktop-control-centre and 03-control-centre-system | The 1440×900 capture has a compact upper-right surface, 2×2 status tiles, sound status and three action tiles. The tight outside corners and mostly white cards differ visibly from the reference. The session truthfully reported absent Bluetooth and audio hardware. Verification of a working volume slider, saved module customization and appearance changes needs a suitable session. |
| Settings and Files, 05-settings-and-files and 10-desktop-files-and-controls | Settings showed the searchable sidebar, yellow selected System row, device header, scaling selector and appearance controls. Its upper corners were rounded and lower corners square. Different window shapes are evident even at native size. The first review had no implemented Files capture beside Control Centre. Its grid/list, favorites and preview hierarchy require a joint capture from a real file manager. |

## Moving background window

A separate native fullscreen Qt application rendered adjoining black and white fields. With live Searchlight above it, I inverted the fields and moved their boundary 40 px. The compositor listed both applications. At (713,290) Searchlight changed from RGB (202,204,209) to (228,230,235). At (900,290) it changed in reverse. The field edge stayed sharp, advancing in a one-pixel step from x793 to x833 as requested by the background application. Thus this sample transmitted roughly 10% of the background intensity change through the header. It provides positive evidence of live alpha. No edge displacement or blur appeared along this scanline, and the Liquid gate remains open.

## Evidence identifiers

Hashes identify the uncropped PNGs retained by the coordinator. The first two were saved in `work/review2/initial`, the window pair in `work/review2/shots`, and the last two in `work/desktop-pkg/session/evidence`.

| Capture | SHA-256 |
| --- | --- |
| resting.png | `91b362efd6507d342c0d97c47ea7b37371eb513c9b59d60df57d0280e76130c0` |
| searchlight.png | `9a00cca49965a075da14a7faedb201a3fb09f8f9f427268cf6bc130cc6c511a6` |
| window-a.png | `d2375a5ece157ec3807ebc9ea56333aa1bbc536af20ad72ba6e730deb130aac1` |
| window-b.png | `304e373e770b83dcd2bc240410f28ec252944d4333770ce88ab1068c0c250dd0` |
| control.png | `dfca515158a7b5539787690fd7da45e25bd2a57aa5a8485575d6b9d60ec7d5e9` |
| settings.png | `94b592c474f4506a15de175ad77ec76605df458acb8eb6c07d2860fb2e3ca51d` |

For the next review, capture the committed integrated source with the original monochrome wallpaper. Match the runtime scenes at 1280×800 logical and 1440×900, identify physical size and scaling, show actual Files and Control Centre together, and test the moving background again on the selected compositor. Include supported and unavailable hardware states, generated inline and expanded content, dock hover and context actions, dark mode and scaled application controls. The full directive also calls for lock, Mission Control, multiple windows and persisted customization. Attach the raw captures, revisions, mode details and evidence of the corresponding native interactions.
