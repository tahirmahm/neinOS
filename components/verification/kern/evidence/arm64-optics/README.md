# ARM64 Wayfire graphics review

An independent reviewer inspected the five original 1440×900 calibration frames, read the source of the two separate native GTK clients, and measured the output independently of the compositor team's analysis. The foreground client draws a fixed, translucent CSS panel. An independent opaque toplevel supplies the diagonal stripes. The second capture moves that source 17 pixels horizontally. The guest ran Debian ARM64 Wayfire 0.9.0, virtio-gpu virgl OpenGL ES 3.2 and Mesa 25.0.7. QEMU TCG provided two virtual CPUs and 1200 MiB RAM. Host llvmpipe/LLVM 19.1.7 under Xvfb supplied software GPU execution. These are native ARM64 guest pixels from a development image. No M1 GPU timings were collected.

| Image measurement | Observed result |
| --- | --- |
| Median strongest horizontal grayscale step in panel interior, 20 scanlines | Alpha 122 levels/pixel, Frost 8, refraction 8 |
| Same measure outside panel | 170.5 levels/pixel in all three modes |
| Best horizontal offset using 320-column least-squares stripe alignment | −2.25 px near upper rim, +2.25 px near lower rim, zero in the middle and outside |
| Same alignment after moving the independent toplevel | Exactly +17 px in the middle under both Frost and refraction |
| Difference between stock Frost and the patched output | 16,705 differing grayscale pixels, all within the 440×190 client. The tested central 320×90 area was identical |

The reduced edge slope measures genuine blur. Opposite-signed rim displacement and motion of the underlying application's stripes demonstrate a live refractive edge. Both can occur while leaving the center readable. The probe does not establish M1 latency, dark-mode contrast, damage-region cost, or full Liquid behavior on every desktop surface. [Independent pixel measurements and exact raw digests](independent-measurements.json)

```sh
python3 components/verification/kern/optical_review.py components/liquid/materials/wayfire/evidence
```

Two additional matched Solid frames show the moving stripes in a 320×20 exterior region while all 28,800 pixels of the central 320×90 area remain identical. Solid therefore obscures the moving source in the sampled interior. Stock and private material code, matching scope and license are documented with the source. [Wayfire implementation and build provenance](../../../../liquid/materials/wayfire/README.md)

## Initial desktop composition on the graphics development guest

The idle scene uses the official 06 monochrome landscape, seven centered, rounded monochrome dock icons and the black center n/9. In the actual Searchlight scene, the full command surface occupies x335–1104 and y199–623, inclusive. That is 53.5% of the screen width and 47.2% of its height, close to the founder's 08 composition. The native top begins at 22.1% of the screen height versus about 15.8% in the original. The input and all three two-line actions are legible, with a visibly quiet backdrop. The top strip is flat and the dock appears brighter and more uniformly white than the reference.

In the initial opt-in calibration compositor, Control Centre is centered. It visibly departs from the top-right position in 09. It displays four actual status tiles, an unavailable audio output and four quick controls. No brightness slider is present on the guest device. The owner is correcting product window placement separately. This calibration frame does not establish placement or stacking of Files and Control Centre together. Actual 1.25×, 1.5× and 2× calibration frames exist at 1440×900 physical. They exercise the test material, while complete interactive application layouts and 2560×1600 on physical hardware require additional runs.

## Supervised desktop comparison

The reviewer then paired all four lossless ARM64 output frames from the normal supervised `neinos-shell session` with the original 07–10 PNGs, checking the founder manifest hashes. This was the same 1200 MiB, two-vCPU TCG graphics development guest at 1440×900, logical scale 1.0, with no NIC. The desktop/settings source was 9ee7cb9 over the 8be12dc development stage. Auto selected stock Frost with refraction disabled for these four product scenes. The separate Stripe calibration above exercised the private refractive mode. [Exact scene and reference digests](supervised-scenes.json)

| Scene | Independent comparison |
| --- | --- |
| Idle | The correct supplied 06 monochrome mountain spans the full output. The centered seven-item tray and central n/9 establish the specified composition. The dock has brighter white icon tiles and the top bar looks flatter than the 07 mockup. |
| Searchlight | Image comparison against the same idle desktop locates the native 770×425 panel at (335,131). Original 08 scaled proportionally to this screen has a footprint of roughly 772×425 starting at (334,142). The corrected native panel sits about 11 pixels higher. Its three two-line actions are legible, with a quiet backdrop. |
| Control Centre | The native panel now opens and stays upper-right. Its visible width (394/1440, 27.4%) closely matches 09. The four tiles, sound state and four utility controls are visible. This VM has no audio output or physical display brightness. Their device-specific options do not appear as working sliders. This makes the panel shorter than the reference. |
| Files with Control Centre | A real Thunar home folder and the upper-right panel are simultaneously visible. The file window spans about 654 pixels (45% of screen width) against about 61% for Files in 10. Its conventional toolbar and location field, narrower sidebar, square lower chrome and blue built-in Desktop/Computer glyphs depart visibly from the reference. The panel slightly overlaps the right window edge. |

The supervised scenes supersede the centered Control Centre in the initial graphics calibration. The snapshot demonstrates a real, integrated desktop. Founder visual approval, physical M1 usability and final sealed-image retesting remain open.

## Revised Files scene and supporting states

The revised native Files window measures 878×586 at (281,118). Its width is now 61.0% of the 1440×900 framebuffer, close to the 61% width of original 10. Standard locations now display monochrome pictograms, including Desktop and Computer. The conventional menu/address toolbar, relatively narrow sidebar and square lower frame remain visible. In the revised composition, the top-right Control Centre overlaps more of the Files toolbar than in the founder original. The updated raw frame is `files-control-large.png`, digest `22c82da6a3cf380b7eab4f4e2d5d7203cf105b5b3dd6950292bf6f6b13927004`. The updated comparison sheet treats this as the Files-and-controls scene. [Revised reference/capture digests](revised-scenes.json)

The reviewer also examined full ARM64 captures of a two-window overview, the Settings system page and the lock screen. The overview displayed the live Settings and Thunar windows. Settings showed a readable navigation sidebar, an actual display entry, appearance selection and rounded edges. The idle lock screen showed a ring on the supplied landscape. The capture alone supports no authentication or timing claim. The developer confirmed Searchlight source bytes in the original 8be12dc development stage matched UI revision 9d1b722. The actual renderer was virgl backed by llvmpipe LLVM 19.1.7. The guest reported 1,162,572 KiB MemTotal and two CPUs.

## R2 native Files, Control Centre and dock review

The independent reviewer rehashed and decoded all ten physical founder-supplied PNGs, then paired the relevant originals with the lossless previous and R2 native frames. The comparison used six actual scenes and local crops of focus, cursor and hover states. The six R2 images came directly from grim in the offline 1200 MiB, two-vCPU ARM64 development guest, running Wayfire 0.9.0-5 at 1440×900, 1×. It used the 8be12dc optical image stage and virgl backed by llvmpipe 19.1.7. Auto selected Frost. The desktop geometry uses bbdfad1, with the final focused/unfocused Files pair using 617e778. [Original and frame hashes, sizes and measured pixel values](r2-scenes.json) · [Native scene manifest](../../../../liquid/shell/tests/evidence/arm64-wayfire-r2/manifest.json)

| Original | What changed in the running desktop | Remaining differences |
| --- | --- | --- |
| 01, 06, 07 desktop | The full-width narrow bar, official grayscale mountain and centered seven-item tray remain visible. The central black n/9 stands out. A 5×5 sample from a secondary tile changed from RGB 241,241,241 to approximately 227,227,228. The outer tray shows visible background relief. | The tray uses about 43% of the screen width against about 47% in 07. The top strip is flatter and the seven glyphs have different visual weights. |
| 02 dock interactions | The hovered n/9 magnifies and shows a readable Searchlight tooltip. The native three-row context menu fits fully on screen with Unpin, Move left and Move right. | The hover changed pixels extend to y896 on a 900-pixel output, leaving little space under the tooltip. The context menu has a more rectangular, flatter surface and fewer actions than the component board. Still frames cannot establish animation cadence. |
| 05, 10 Files | A single native header contains menu, navigation, breadcrumbs and search. Moving the 878-pixel window to x170 and the 353-pixel Control Centre to x1079 changed a 125-pixel overlap into a 31-pixel gap. All four columns and header controls remain visible. In the Documents cell, focused selection has 4,932 exact Schiphol-yellow pixels. The same region has 4,933 neutral RGB 234,234,235 pixels after Control Centre gains focus. Both former blue selection colors have zero pixels in the final measured area. | The real home directory has a narrow gray sidebar, generous empty space below eight small icons and relatively square window edges. It lacks the concept's large content title, individual item descriptions and the separate inspector shown on board 05. |
| 03, 09 Control Centre | The compact upper-right panel contains four two-line state tiles, an honest sound-output status and four quick controls. The paired scene keeps the entire Files header visible. | No usable backlight, Bluetooth adapter or audio output was exposed by this guest. The two large working sliders in the original therefore do not appear in this scene. The panel is shorter and visually quieter, and the original's glass-edge depth is less apparent. |

The intermediate R2 selection was blue in both focused and inactive states. The final row above uses the corrected, directly inspected active and inactive pair. The comparison establishes these observed layouts and interactions on the graphics development guest. The actual sealed-image scene set, Apple Silicon UTM performance and founder visual approval remain separate gates.

With the licensed originals present locally, the following verifier hashes them, decodes the captured samples, writes numerical results and creates a private three-column contact sheet. Keep the sheet with the supplied artboards.

```sh
python3 components/verification/kern/r2_review.py /path/to/founder-handoff \
    /path/to/previous-native-frames /path/to/r2-native-frames /new/private/review-directory
```
