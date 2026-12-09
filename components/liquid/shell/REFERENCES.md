# Read-only native desktop references

## MacShell

Reviewed commit `a4144b3db29f9c075545524efc268e6f66e77ba5`. The root license is MIT, copyright 2026 Rickky. Included platform-branded assets would require a separate provenance review before reuse. [Pinned source and license](https://github.com/0-ss/MacShell/tree/a4144b3db29f9c075545524efc268e6f66e77ba5)

The dock and menu bar are Qt Quick components hosted by Quickshell. They rely on Hyprland IPC for window operations and layer rules for the ordinary compositor blur. Custom refraction is a separate QML shader path fed by `GlassCapture` and per-window capture, with retained frames and recovery timers. The shell uses the Quickshell PipeWire service and also calls NetworkManager and other host tools. [Dock implementation](https://github.com/0-ss/MacShell/blob/a4144b3db29f9c075545524efc268e6f66e77ba5/MacShell/MacDock.qml) · [Capture implementation](https://github.com/0-ss/MacShell/blob/a4144b3db29f9c075545524efc268e6f66e77ba5/MacShell/GlassCapture.qml)

The interaction study reinforces short hover labels over one icon tray, a compact menu anchored to its control, hardware-specific rows, scrollable settings, and timed display confirmation. The labwc adapter implements the compatible native menu and window interaction using its own controls and assets. Hyprland commands, platform artwork, and window capture are outside that integration.

## Liquid-Glass-Dock-QML

Reviewed commit `b9bd9630b59c973861d3bd6a4d7759deff81dc88`. The root license is MIT, copyright 2026 SurajPratapSharma. [Pinned source and license](https://github.com/Ss168638/Liquid-Glass-Dock-QML/tree/b9bd9630b59c973861d3bd6a4d7759deff81dc88)

The project demonstrates Qt Quick icon magnification and shader effects with a Python or C++ backend. Both backends use `QScreen::grabWindow(0)` for live desktop images. The Windows path uses display-affinity settings to keep its own surface out of that capture. The default DockModel contains platform-inspired sample entries and preset running flags. [Python implementation](https://github.com/Ss168638/Liquid-Glass-Dock-QML/blob/b9bd9630b59c973861d3bd6a4d7759deff81dc88/app.py) · [C++ implementation](https://github.com/Ss168638/Liquid-Glass-Dock-QML/blob/b9bd9630b59c973861d3bd6a4d7759deff81dc88/main.cpp)

The review confirmed that subdued hover feedback and small running indicators fit the neinOS tray. Input targets remain stable during hover. Current running indicators reflect live Wayland toplevels. The Solid tray uses original neinOS code and visual assets.

## KERN stack review on December 9, 2026

The host-native development session uses Debian labwc 0.8.3, wlroots 0.18.2 with Pixman, GTK layer shell 0.9 and Qt Quick controls. The normal session actually starts the compositor, wallpaper, menu, dock, file manager and system pane. App-owned RGBA and the compositor's source-over blend provide translucent chrome. The shader trial in the earlier handover used an app-owned texture. KWin's separately measured optical trial was X11-only. Neither result qualifies the current session for Liquid.

| Candidate and examined revision | Finding |
| --- | --- |
| [Cutefish 5589a98](https://github.com/cutefishos/cutefish/blob/5589a98d0ef9ddb60e06725760a711a71bdf5ab7/docs/building.md) | Debian 13 ARM64 is an upstream target. Its rewritten C++/Skia environment includes its own Wayland compositor and shell. Upstream requires seven component repositories and trusted absolute installation paths under /usr. A bounded metadata and build-requirement inspection did not establish a runnable guest or a packaged migration of the existing session. Root documentation is BSD-3-Clause. Components require individual license review. |
| [Lickintosh 1d29d94](https://github.com/kelian-4/lickintosh/tree/1d29d9498aff4a18ba4fcbf47634bff3f33991a0) | GPL-3.0 shell with configurable Control Centre and dock. Its documented minimums are Hyprland 0.57 and Quickshell 0.3. The checkpoint's matched native Hyprland trial failed renderer startup. |
| [eqSh 2eea698](https://github.com/eq-desktop/eqsh/tree/2eea698ec832a1b3dacb8cd5d566a5416cb11dff) | Apache-2.0 Quickshell environment targeted at Hyprland. Examined as a visual reference. No service or installer imported. |
| [Quickshell 9b0f339](https://github.com/quickshell-mirror/quickshell/tree/9b0f339b19057f4731bf3b48293307d7ef241671) and [penso/dock ed4284d](https://github.com/penso/dock/tree/ed4284d4b57b33214deaf3cfd7f3c3e66280d239) | LGPL-3.0 shell toolkit and MIT dock. Adopting either requires another compatible Qt runtime integration. The retained GTK layer-shell path already handles toplevel focus, drag ordering and monitor scale. |
| [HyprGlass 5800533](https://github.com/hyprnux/hyprglass/tree/5800533c964d9ad0c54f2111ecd9f859cfc6321c), [liquid-rust e5558ce](https://github.com/al1h3n/liquid-rust/tree/e5558cea5c52d5c73ab4a3e01056868ab4a0d1f4) and [KWin Effects Glass a589608](https://github.com/4v3ngR/kwin-effects-glass/tree/a589608d036b3742b3cbae1632428419ededadb3) | Reviewed current repository metadata and the archived experimental results. Their respective BSD-3-Clause, Apache-2.0 and GPL-3.0 code is outside the installed shell. The host offers no DRM device for the previous Wayfire or nested KWin Wayland GL paths. |

This development path prioritizes the verified launch, display and persistence interfaces. Production compositor choice and accelerated ARM64 optical acceptance remain open. No upstream shell installer was run.

The Cutefish compositor revision [bcbb039](https://github.com/cutefishos/cutefish-compositor/tree/bcbb039edfd4ac0bf2f5ccb628cbe3800ac86bb3) includes DRM and headless backends and its own cutefish-surface-blur-v1 protocol. Its source lists Chromium and sommelier notices and an APSL-2.0 pointer-acceleration component. The matching toolkit, framework and core heads were 3889473e649e2e832e884d26018bd6841a5204c2, 0378ba375581b7e8426ee4ff29062e2578805f44 and e2787e24b88439619d2daacdf41854ba5219fc9a. The four component GitHub release endpoints returned empty lists in this review. A source build or validated distribution image remains necessary to compare its renderer directly.
