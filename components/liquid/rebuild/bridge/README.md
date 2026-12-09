# Experimental native compositor bridge

This trial preserves the shared Qt geometry and compositor integration explored after the founder reopened the visual gate. It is archived separately from the Sprint III engineering checkpoint. The founder rejected the visual direction and stopped further experiments.

The C++ bridge compiled against Debian 13 Qt 6.8.2 and KDE Frameworks 6.13. In a private Xvfb/KWin 6.3.6 session, its capability query reported Frost using the real KDE backdrop protocol. The separate QML-window attachment smoke stopped with a deleted nested Qt window wrapper. Whole-shell effect bindings, ARM64 Wayland compatibility and product acceptance remain open. The bridge was never staged in a released image.

The bounded experiment applies compositor blur to the registered native surface's interior region. It consumes the existing appearance preference and performs no screen capture. The KWin shader port and the other native trials have their own isolated source branches and evidence.
