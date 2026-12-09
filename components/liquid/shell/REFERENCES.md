# Read-only native desktop references

## MacShell

Reviewed commit `a4144b3db29f9c075545524efc268e6f66e77ba5`. The root license is MIT, copyright 2026 Rickky. Included platform-branded assets would require a separate provenance review before reuse. [Pinned source and license](https://github.com/0-ss/MacShell/tree/a4144b3db29f9c075545524efc268e6f66e77ba5)

The dock and menu bar are Qt Quick components hosted by Quickshell. They rely on Hyprland IPC for window operations and layer rules for the ordinary compositor blur. Custom refraction is a separate QML shader path fed by `GlassCapture` and per-window capture, with retained frames and recovery timers. The shell uses the Quickshell PipeWire service and also calls NetworkManager and other host tools. [Dock implementation](https://github.com/0-ss/MacShell/blob/a4144b3db29f9c075545524efc268e6f66e77ba5/MacShell/MacDock.qml) · [Capture implementation](https://github.com/0-ss/MacShell/blob/a4144b3db29f9c075545524efc268e6f66e77ba5/MacShell/GlassCapture.qml)

The interaction study reinforces short hover labels over one icon tray, a compact menu anchored to its control, hardware-specific rows, scrollable settings, and timed display confirmation. The labwc adapter implements the compatible native menu and window interaction using its own controls and assets. Hyprland commands, platform artwork, and window capture are outside that integration.

## Liquid-Glass-Dock-QML

Reviewed commit `b9bd9630b59c973861d3bd6a4d7759deff81dc88`. The root license is MIT, copyright 2026 SurajPratapSharma. [Pinned source and license](https://github.com/Ss168638/Liquid-Glass-Dock-QML/tree/b9bd9630b59c973861d3bd6a4d7759deff81dc88)

The project demonstrates Qt Quick icon magnification and shader effects with a Python or C++ backend. Both backends use `QScreen::grabWindow(0)` for live desktop images. The Windows path uses display-affinity settings to keep its own surface out of that capture. The default DockModel contains platform-inspired sample entries and preset running flags. [Python implementation](https://github.com/Ss168638/Liquid-Glass-Dock-QML/blob/b9bd9630b59c973861d3bd6a4d7759deff81dc88/app.py) · [C++ implementation](https://github.com/Ss168638/Liquid-Glass-Dock-QML/blob/b9bd9630b59c973861d3bd6a4d7759deff81dc88/main.cpp)

The review confirmed that subdued hover feedback and small running indicators fit the neinOS tray. Input targets remain stable during hover. Current running indicators reflect live Wayland toplevels. The Solid tray uses original neinOS code and visual assets.
