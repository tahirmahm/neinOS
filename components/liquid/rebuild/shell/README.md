# Experimental native shell

This retained visual experiment provides a slim menu bar, centered dock and independent Control Centre using the shared neinOS visual module. It remains unaccepted. It lives outside the installed shell and carries no release or image changes.

The Wayland path uses real LayerShellQt windows with distinct menu, dock, control and input-dismissal roles. The X11 path places the same native QML surfaces in the test compositor's work area. The optional sibling `bridge/visual_effects.py` supplies the active material profile and requests the native compositor effect. With a Solid profile the prototype's menu scrim, dock coating and Control Centre may be inspected as fallback visuals. Separate optical tests establish compositor blur and displacement.

The menu and dock call fixed native app launchers. The shell reads actual Wayland window state where the existing `wlrctl` adapter is available. The Control Centre reads the existing Settings service adapters and provides a volume range, appearance preference and supported device controls. The app launch bridge uses the sibling native app preview when available.

## Native evidence retained before the pause

- The desktop and dock ran as Qt 6.8.2 native windows on isolated x86-64 labwc 0.8.3 with Pixman. LayerShellQt 6.3.4 came from signed Debian metadata. The 1280×800 desktop capture shows the running Solid fallback, n/9 and original pictograms. [Native desktop and dock](evidence/wayland-desktop-1280.png)
- A pointer click on the menu toggled the real anchored Control Centre. The 1280×800 capture shows the live virtual sink from private PipeWire and WirePlumber. Its appearance and audio state come from the normal adapters. The capture predates the final shaped-window resize callback correction. The UI volume write and 1440×900 pass are pending. [Native Control Centre](evidence/wayland-control-centre-1280.png)
- The final source includes an X11 placement path, real compositor bridge registration, and the callback correction. Its integrated KWin capture and final interaction sweep are pending.

The menu, dock and control hierarchy draw on the pinned MacShell functional layout and stock platform interaction guidance. The implementation uses original neinOS visual assets and native protocol adapters. [Pinned MacShell reference](https://github.com/0-ss/MacShell/tree/a4144b3db29f9c075545524efc268e6f66e77ba5)
