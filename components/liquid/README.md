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
