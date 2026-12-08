# Desktop foundation selection

Selected for the DELTA development image.

Genesis used a 3,366,912,000-byte Fedora KDE live image. Its reported guest
initrd took 170.500 s versus 49.916 s on stock Fedora in single loaded TCG
observations. The founder also experienced blocked applications, small
controls and a failing browser profile. These observations motivate separate
investigation of live-root setup, first-run services and the shell. They do
not establish which factor dominated the M1/UTM result.

The selected candidate starts with a digest-pinned Debian 13 ARM64 UEFI cloud
disk and the standard Debian ARM64 kernel. The donor cloud kernel lacks the
virtio DRM configuration needed for the Wayland graphics trial. The build
installs the signed and pinned package closure in a writable persistent disk.
Normal use opens a local session with a writable non-root home, native labwc,
Waybar, and an on-demand Qt palette. The same normal session launches files,
editor, browser and terminal independently of Core.

A minimal Fedora composition and standalone KWin remain options. This campaign
did not produce equivalent installable builds for those alternatives. labwc
was selected because a native layer shell, window state and software rendering
could be exercised using the available Debian closure. Quickshell is a native
shell toolkit, and its layer/window protocols would still need validation on
the selected compositor. The working implementation uses GTK Waybar layers and
PySide6 Qt Quick for the palette. Material profiles use supported alpha and
opaque surfaces without claiming compositor blur or refraction.
