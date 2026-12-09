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
