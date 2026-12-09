# Searchlight over the first-run Setup window

The initial ARM64 image exposed Setup's title and controls through Searchlight. To check the correction, the independent reviewer opened the actual native Setup and Searchlight clients in a labwc 0.8.3 headless Wayland session on x86-64. The renderer was Pixman. Both clients used Debian Qt 6.8.2 and PySide6 6.8.2.1, the software Qt Quick renderer, a 1440×900 output and scale 1.0. No native Wayfire material was available.

For each build, the reviewer launched Setup, opened Searchlight above it and captured the full output through grim. Then the reviewer terminated only Setup while leaving Searchlight open and captured the same output again. Under revision 9d1b722, Setup's title and right-side buttons remained visible through Searchlight. Under revision 12e138a these shapes disappeared. Across a 712×350 region in the fixed scene the only residual change was the 1×34 blinking text caret. All pixels within the separate route selection area stayed identical when the underlying application disappeared. [Numerical observations and frame digests](measurements.json)

| Build | Over native Setup | Over wallpaper |
| --- | --- | --- |
| 9d1b722 | [Before](before-over-setup.png) | [Before, Setup closed](before-over-wallpaper.png) |
| 12e138a | [After](after-over-setup.png) | [After, Setup closed](after-over-wallpaper.png) |

These are x86-64 Wayland regression frames. The original packaged ARM64 image is documented separately. [Original ARM64 result](../formula-host/guest-visual-review.md)
