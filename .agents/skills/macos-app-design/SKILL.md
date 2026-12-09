---
name: macos-app-design
description: Translate macOS-quality desktop interaction into distinctive native neinOS windows, dock, Control Centre, and System Settings without carrying over proprietary assets or APIs.
license: MIT
---

# Familiar desktop interaction in neinOS

Use the Mac reference for coherence, predictable window behavior, pointer precision and keyboard parity. The implementation and visual identity belong to neinOS. Use the project's licensed typography, pictograms and n/9 mark. [Designing for macOS](https://developer.apple.com/design/human-interface-guidelines/designing-for-macos)

## Review actual surfaces

- **Dock.** Center one floating tray and align equal-size targets on a single baseline. Optically balance pictogram weights. Let a state marker communicate running apps and show text on demand. A click has a real launch or focus result. Inspect the result with multiple windows and across workspace changes. Test pin, unpin, drag, context actions, hover labels and persistence when the build exposes them.
- **Top bar and Control Centre.** Keep access to system controls in a familiar stable screen region. Give connectivity, appearance and sound a useful order. Place full-width input ranges where their current value is readable, and provide keyboard control. A reduction in viewport height must scroll or reflow. Hide unsupported devices or show a truthful unavailable state. Check dismissal, outside click, keyboard escape and the return to the initiating control where supported.
- **Settings.** Use a searchable, stable sidebar and a scrolling detail pane. A setting search should lead to its actual control, preserving navigation context. Keep transitions short and make change, reset, invalid value and restore behavior visible. Test display keep and timeout separately. An independently restarted native process must observe the persisted value.
- **Windows and keyboard.** Center the normal content area within compositor-supported decorations. Preserve predictable focus and tab order. Avoid stealing focus from another window. Keep real actions available with visible shortcuts or reachable Tab navigation. At small logical work areas, preserve legible targets by reflowing or scrolling. Test loss of focus and return from Firefox and the file manager.

Identify details that the current Wayland protocol does not support. Label the actual result and be precise about what was exercised. Use an installed native image for product acceptance and its regular application launchers and services. Apply the [native review procedure](../NATIVE_REVIEW.md).

[Research sources and licensing](../SOURCE_AUDIT.md)
