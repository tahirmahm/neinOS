# KERN native desktop

The native GTK menu bar, floating dock, Searchlight and Control Centre share one Wayland session. Super+Space or Super+K opens Searchlight. The Intelligence menu includes saved Objectives, synthesis models, Sprint III Intelligence and Workflows. Super+A opens the application launcher, Super+E opens Files, Super+Enter opens Terminal, and Super+1–3 switches workspaces.

The dock sizes itself to the logical output. Desktop & Dock preferences control its size, spacing, alignment, magnification and auto-hide. The bottom-edge strip reveals the hidden dock. Right-click a running icon to focus or minimize it, pin or unpin it, or move its position. Drag a pinned tile onto another to reorder. Running dots use compositor toplevels. Reduced motion suppresses glyph magnification. Existing settings and pin order survive upgrades.

Thunar supplies file operations. The packaged Xfce Tumbler service generates local previews for its native thumbnail view and Preview pane on demand. A scoped GTK theme and monochrome places and device icons adapt its file view. On first use the shell sets Thunar’s native header bar and breadcrumb controls and seeds the window size from the logical output. Existing preferences take precedence. Ctrl+L edits the path, F10 opens the file menu and Ctrl+M toggles the full menu bar. On wide Wayfire outputs a newly opened, floating Files window leaves room for compact Control Centre when its saved width permits. The user can freely move, resize and tile it. [Upstream comparison](REFERENCES.md)

## Compositor and materials

On a supported DRM render node the session starts Wayfire with the bundled configuration, then waits for the native shell to map. The compositor performs scoped backdrop blur on the dock, bar, Searchlight and Control Centre. Super+Tab opens Wayfire's interactive window overview. The arrangement of Searchlight and Control Centre follows the current output work area. Super+L uses swaylock and PAM with a configured local password. Initial account enrollment is available on tty2.

The optional calibrated refraction library lives under `/usr/lib/neinos/wayfire/refraction`. Its binary and the stock blur plugin must match the installed integrity manifest before the session passes it to the compositor loader. Auto selects Frost on the qualified Wayfire configuration. An explicit Liquid preference enables edge displacement when the authenticated compositor maps the verified library. Solid and Translucent unload the blur plugin. `neinos-materials` reports the currently active profile.

The session launcher uses labwc for a conventional software-rendered guest, an explicit Solid startup, or an existing custom labwc profile. A failed Wayfire startup also returns to labwc. The session supervisor records the selected path under `$XDG_STATE_HOME/neinos-shell/session.log`, normally `~/.local/state/neinos-shell/session.log`. Set `NEINOS_DESKTOP_BACKEND=labwc` to select this path explicitly. On a QEMU Virtual output that advertises a tiny preferred EDID, KERN chooses 1440×900 or 1280×800 from the supported modes at first use and remembers later user-selected sizes. Physical displays keep their own configuration. The native bar, dock and applications run on either compositor. The packaged alpine artwork and shared design tokens are under `/usr/share/neinos-sprint3/design`.

## Verification

Run the compositor and Thunar regression suite with `python3 -m unittest discover -s components/liquid/shell/tests` from the repository root. The cases cover fallback on failed launch and missing mapped layers, clean exit, profile changes, framed IPC, placement on compact outputs, initial Thunar sizes and preservation of user geometry. Packaged-image checks require a booted native desktop and real input.
