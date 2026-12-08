# Liquid command palette

Liquid is a native Qt 6 Quick application for the neinOS command palette. It launches
registered applications, searches indexed text, sends an explicit inference request,
and submits deterministic multi-query workflows. Enter a task ID to check its status,
replay its saved steps or cancel it. The palette does not embed a web engine. Service replies are rendered as
plain text and the application only connects to the session's neinOS Unix socket.

## Install on Fedora KDE

Install Fedora's `python3-pyside6` package. Install Inter and IBM Plex Mono when the
system provides them. Qt chooses the system sans-serif if Inter is unavailable.
Stage the application from the repository root:

```sh
DESTDIR=/path/to/package-root PREFIX=/usr components/liquid/install.sh
```

The installed command is `neinos-liquid`. The desktop entry registers
**Meta+Shift+Space** with KDE. If that combination is already assigned, select another
in Plasma's Shortcuts settings or launch **neinOS Command Palette** from the app menu.
Start the integrated `neinosd` user service before running commands. The client
reports a connection error if the service or session socket is unavailable.

The appearance selector persists per user. Liquid draws a translucent surface
and two edge highlights. Frost uses stronger opacity. Solid is opaque. These
modes use Qt Quick rectangles and work with the software renderer. Compositor
background blur is not required and is not enabled by this implementation.
The monogram is a manual vector tracing from the supplied neinOS reference
board. Wayfinding icons are original vectors.

## Development verification

From this directory, install the pinned development bindings and run the test suite:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python -m unittest discover -s tests -v
desktop-file-validate org.neinos.Palette.desktop
```

The tests use a fixture server to verify real Unix socket I/O and render the actual
QML window in all three modes. The fixture is only used in tests. Launch the native
window against the installed daemon for system integration verification:

```sh
python palette.py
```

To capture the palette rendered by Qt Quick with an isolated settings directory:

```sh
XDG_CONFIG_HOME="$(mktemp -d)" QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software \
    python palette.py --rendering Liquid --capture palette.png
```

Offscreen capture verifies the palette itself. Guest compositor appearance and
global-shortcut activation require testing in a running Plasma session.

Use the following from this component directory to exercise the Files and Agents
tabs through actual clicks and keyboard input against a built integration daemon.
The smoke test launches a disposable daemon with an authorized sample document.
It asserts successful retrieval, workflow execution and replay, and captures the
rendered Qt windows.

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python tests/live_palette.py \
    --daemon ../../integration/target/debug/neinosd --capture-directory /tmp/neinos-palette-smoke
```

# DELTA desktop session

DELTA's desktop uses labwc for window management, swaybg for wallpaper, and one
Waybar process for the status bar and both dock sections. Pinned apps run
conventional commands directly or focus an existing window via `wlrctl`.
The second dock section is populated by the compositor's foreign-toplevel protocol. Click a running window to focus it or
right-click to toggle minimisation. There is no daemon wait or periodic IPC
check in the normal desktop path. The native GTK Control Center starts on
demand and checks Core only when opened.

Stage from the repository root:

```sh
DESTDIR=/path/to/package-root PREFIX=/usr components/liquid/install.sh
```

On Debian 13, install `labwc waybar swaybg fuzzel thunar foot mousepad firefox-esr
python3-gi gir1.2-gtk-3.0 wlr-randr wlrctl`. Add `wireplumber` for audio controls and
`mako-notifier` for desktop notifications. Use an Inter font package or font
installation if available. The Qt intelligence palette needs PySide6 Essentials.
Wayland-native conventional apps do not depend on Qt or Core.

Start `neinos-shell session` inside the desktop login. Use `dbus-run-session`
only when the login has no session bus. The package supplies labwc configuration
under `/usr/share/neinos-shell/labwc`. A full override directory at
`$XDG_CONFIG_HOME/neinos-shell/labwc` is used when it contains an `rc.xml`.

| Key | Action |
| --- | --- |
| Super + Space | Search installed applications |
| Super + Shift + Space | Intelligence palette |
| Super + Period | Control Center |
| Super + E | Files |
| Super + Return | Terminal |
| Alt + Tab | Switch windows across workspaces |
| Super + W | Workspace menu |
| Super + 1, 2, 3 | Switch workspace |
| Super + Shift + 1, 2, 3 | Move the active window to a workspace |
| Super + Left or Right | Snap a window |
| Super + Up | Toggle maximisation |

The workspace menu also appears on the desktop context menu. The dock
Workspaces shortcut opens the keyboard guide because this labwc version
does not publish workspace identities to the layer-shell client.

The Control Center applies per-output scale through Wayland output management
and saves the accepted choice. It offers scales that leave at least 600×450
logical pixels. Auto material selects Solid for an explicitly software-rendered
session and Frost otherwise. Liquid and Frost use actual translucent surfaces,
with stronger opacity for Frost. Labwc does not provide backdrop blur or optical
refraction in this configuration. Window geometry and title bars are managed
by labwc where clients support server-side decoration.

## Native compositor smoke test

Run within a disposable Linux test environment with the stage installed and
`dbus-run-session grim wlrctl wlr-randr` available. The following test starts a
new pixman labwc compositor with its own XDG directories. It captures the actual
Wayland outputs and verifies the app windows using the foreign-toplevel protocol.

```sh
components/liquid/tests/headless_shell.sh /tmp/neinos-shell-smoke
```

The test covers the desktop layers, Thunar, Foot, Mousepad, the Control Center
and the application launcher with Core stopped. Test VM graphics, keyboard
input, the browser profile and audio separately on the release candidate.

## Scoped reports and approval

The **Reports** tab starts a run in the daemon's configured project. Enter the
objective and a new relative destination ending in `.md` or `.txt`. Refresh the
run to display its draft and source paths. Review the plain-text draft, then use
**Review approval** and **Create file** to request creation. The client sends the
proposal for that exact displayed run. Core checks authorization, current source
versions and an unoccupied destination before committing. A cancelled review
keeps the draft available for another review. The tab reports unavailable status
if the project or local model is missing.

To verify using the actual native palette, start an OpenAI-compatible local
inference server on `127.0.0.1:11434` and use an integrated DELTA daemon. The
verification starts its own service in a private temporary project and uses
synthetic source documents. It checks that rejection leaves no file and that
the approved file exactly matches the displayed draft.

```sh
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software python tests/live_reports.py \
    --daemon ../../integration/target/debug/neinosd --model qwen2.5 \
    --capture-directory /tmp/neinos-report-smoke
```
