#!/usr/bin/env python3
"""Native DELTA desktop session and on-demand controls."""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

DATA = Path(__file__).resolve().parent
APPS = {
    "files": ["thunar", str(Path.home())],
    "browser": ["firefox-esr"],
    "terminal": ["foot"],
    "editor": ["mousepad"],
    "palette": ["neinos-liquid"],
}
APP_IDS = {
    "files": ("thunar", "org.xfce.Thunar"),
    "browser": ("firefox-esr", "firefox", "org.mozilla.firefox"),
    "terminal": ("foot",),
    "editor": ("mousepad", "org.xfce.mousepad"),
    "palette": ("org.neinos.Palette",),
}
MATERIALS = {
    "Auto": None,
    "Liquid": ("rgba(21, 29, 42, .875)", "rgba(231, 237, 245, .863)", "rgba(255, 255, 255, .569)", "rgba(255, 255, 255, .949)"),
    "Frost": ("rgba(25, 32, 43, .965)", "rgba(237, 241, 247, .941)", "rgba(255, 255, 255, .749)", "#ffffff"),
    "Solid": ("#1c2431", "#ebeff4", "#fcfcfd", "#dce6f0"),
}
SCALES = ("1", "1.25", "1.5", "1.75", "2")


def config_directory():
    return Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "neinos-shell"


def load_settings():
    try:
        data = json.loads((config_directory() / "settings.json").read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as out:
        temporary = Path(out.name)
        try:
            out.write(data)
            out.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def save_settings(settings):
    atomic_write(config_directory() / "settings.json", json.dumps(settings, indent=2) + "\n")


def shell_runtime():
    directory = Path(os.environ["XDG_RUNTIME_DIR"]) / "neinos-shell"
    directory.mkdir(mode=0o700, exist_ok=True)
    return directory


def material(settings):
    choice = settings.get("appearance", "Auto")
    if choice in ("Liquid", "Frost", "Solid"):
        return choice
    renderer = os.getenv("WLR_RENDERER", "").lower()
    software = renderer in ("pixman", "software") or os.getenv("LIBGL_ALWAYS_SOFTWARE") == "1"
    return "Solid" if software else "Frost"


def update_style(settings):
    colors = MATERIALS[material(settings)]
    imports = DATA / "waybar/style.css"
    # GTK CSS requires @import before all other statements.
    content = f'@import url("{imports.as_uri()}");\n'
    for name, value in zip(("status_surface", "dock_surface", "dock_tile", "dock_hover"), colors):
        content += f"@define-color {name} {value};\n"
    stylesheet = shell_runtime() / "style.css"
    # The monitor follows in-place writes on GTK/Waybar versions without atomic
    # rename support. Session preferences themselves are still saved atomically.
    stylesheet.write_text(content, encoding="utf-8")
    return stylesheet


def run_command(command):
    return subprocess.run(command, capture_output=True, text=True, timeout=4, check=True).stdout


def outputs():
    if not shutil.which("wlr-randr"):
        return {}
    try:
        data = json.loads(run_command(["wlr-randr", "--json"]))
        return {
            entry["name"]: entry
            for entry in data
            if isinstance(entry, dict) and entry.get("enabled") and isinstance(entry.get("name"), str)
        }
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        return {}


def safe_scales(info):
    modes = info.get("modes", [])
    current = next((mode for mode in modes if mode.get("current")), {})
    width, height = current.get("width", 0), current.get("height", 0)
    if info.get("transform") in ("90", "270", "flipped-90", "flipped-270"):
        width, height = height, width
    return tuple(scale for scale in SCALES if width / float(scale) >= 600 and height / float(scale) >= 450)


def apply_scale(output, scale):
    if scale not in SCALES:
        raise ValueError("Unsupported display scale")
    run_command(["wlr-randr", "--output", output, "--scale", scale])


def autostart():
    settings = load_settings()
    preferences = settings.get("outputs")
    screens = outputs() if isinstance(preferences, dict) and preferences else {}
    for name, scale in preferences.items() if isinstance(preferences, dict) else ():
        if name in screens and scale in safe_scales(screens[name]):
            try:
                apply_scale(name, scale)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"neinos-shell: preferred display scale could not be applied: {error}", file=sys.stderr)
    stylesheet = update_style(settings)
    commands = [
        ["swaybg", "-i", str(DATA / "assets/rasp-ridge.png"), "-m", "fill"],
        ["waybar", "-c", str(DATA / "waybar/config.json"), "-s", str(stylesheet)],
        ["mako"],
    ]
    for command in commands:
        if shutil.which(command[0]):
            subprocess.Popen(command, stdin=subprocess.DEVNULL)
    if os.getenv("DBUS_SESSION_BUS_ADDRESS") and shutil.which("dbus-update-activation-environment"):
        variables = ["WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE"]
        subprocess.run(["dbus-update-activation-environment", "--systemd",
                        *[variable for variable in variables if variable in os.environ]], check=False)
    ready = Path("/usr/lib/neinos/delta-session-ready")
    if os.access(ready, os.X_OK):
        subprocess.run([str(ready)], check=False)


def session():
    os.environ["XDG_CURRENT_DESKTOP"] = "neinOS"
    os.environ["XDG_SESSION_DESKTOP"] = "neinos-delta"
    os.environ["XDG_SESSION_TYPE"] = "wayland"
    os.environ.setdefault("MOZ_ENABLE_WAYLAND", "1")
    user_config = config_directory() / "labwc"
    selected = user_config if (user_config / "rc.xml").is_file() else DATA / "labwc"
    os.execvp("labwc", ["labwc", "-C", str(selected)])


def service_health():
    runtime = os.getenv("XDG_RUNTIME_DIR")
    if not runtime:
        return "Unavailable"
    request = b'{"v":1,"id":"desktop-health","method":"system.ping","params":{}}\n'
    try:
        with socket.socket(socket.AF_UNIX) as connection:
            connection.settimeout(0.35)
            connection.connect(str(Path(runtime) / "neinos/core.sock"))
            connection.sendall(request)
            with connection.makefile("rb") as stream:
                frame = stream.readline(4097)
        reply = json.loads(frame)
        if isinstance(reply, dict) and reply.get("id") == "desktop-health" and "result" in reply:
            return "Available"
    except (OSError, ValueError):
        pass
    return "Unavailable"


def focus_application(app):
    if not shutil.which("wlrctl"):
        return False
    try:
        run_command(["wlrctl", "toplevel", "focus", *[f"app_id:{name}" for name in APP_IDS[app]]])
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def start_program(command):
    os.execvp(command[0], command)


def gtk():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk
    GLib.set_prgname("org.neinos.Controls")
    return Gdk, Gtk


def dialog_message(title, detail):
    _, Gtk = gtk()
    dialog = Gtk.MessageDialog(
        text=title, secondary_text=detail, buttons=Gtk.ButtonsType.CLOSE,
        message_type=Gtk.MessageType.INFO,
    )
    dialog.run()
    dialog.destroy()


def run_workspace_guide():
    dialog_message(
        "Workspaces",
        "Open the workspace menu with Super + W or right-click the desktop.\n\n"
        "Switch workspace · Super + 1, 2 or 3\n"
        "Move the current window · Super + Shift + 1, 2 or 3\n"
        "Switch open windows · Alt + Tab",
    )


def control_center():
    Gdk, Gtk = gtk()
    state = load_settings()
    app = Gtk.Application(application_id="org.neinos.Controls")

    def activate(application):
        existing = application.get_active_window()
        if existing:
            existing.present()
            return
        window = Gtk.ApplicationWindow(application=application, title="Control Center")
        window.set_default_size(488, 365)
        window.set_icon_from_file(str(DATA / "assets/mark-dark.svg"))
        provider = Gtk.CssProvider()
        provider.load_from_path(str(DATA / "controls.css"))
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        surface = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        surface.set_name("controls")
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroller.add(surface)
        window.add(scroller)
        heading = Gtk.Box(spacing=12)
        heading.pack_start(Gtk.Image.new_from_file(str(DATA / "assets/mark-28.png")), False, False, 0)
        title = Gtk.Label(label="Control Center", xalign=0)
        title.set_name("heading")
        heading.pack_start(title, True, True, 0)
        surface.pack_start(heading, False, False, 6)

        status = Gtk.Label(xalign=0)
        status.set_line_wrap(True)
        status.set_name("feedback")

        def row(label, control):
            row_box = Gtk.Box(spacing=15)
            row_box.set_name("control-row")
            row_box.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
            row_box.pack_end(control, False, False, 0)
            surface.pack_start(row_box, False, False, 0)

        appearance = Gtk.ComboBoxText()
        for value in MATERIALS:
            appearance.append(value, value)
        appearance.set_active_id(state.get("appearance", "Auto") if state.get("appearance") in tuple(MATERIALS) else "Auto")

        def set_appearance(widget):
            state["appearance"] = widget.get_active_id()
            try:
                save_settings(state)
                update_style(state)
                status.set_text(f"{material(state)} material applied.")
            except OSError:
                status.set_text("Could not save the selected material.")

        appearance.connect("changed", set_appearance)
        row("Material", appearance)

        screens = outputs()
        if screens:
            for name, info in screens.items():
                choice = Gtk.ComboBoxText()
                active = f'{info.get("scale", 1):g}'
                scales = safe_scales(info)
                if active not in scales:
                    choice.append(active, f"{float(active) * 100:.0f}% (current)")
                for scale in scales:
                    choice.append(scale, f"{float(scale) * 100:.0f}%")
                choice.set_active_id(active)

                def on_scale(widget, output=name, choices=scales):
                    scale = widget.get_active_id()
                    try:
                        if scale not in choices:
                            return
                        apply_scale(output, scale)
                    except (OSError, subprocess.SubprocessError):
                        status.set_text("The display rejected this scale.")
                        return
                    if not isinstance(state.get("outputs"), dict):
                        state["outputs"] = {}
                    state["outputs"][output] = scale
                    try:
                        save_settings(state)
                        status.set_text("Display scale applied.")
                    except OSError:
                        status.set_text("Scale applied for this session. Could not save the preference.")

                choice.connect("changed", on_scale)
                row("Display scale" if len(screens) == 1 else f"Scale · {name}", choice)

        if shutil.which("wpctl"):
            audio = Gtk.Box(spacing=7)
            for label, change in (("−", "5%-"), ("+", "5%+"), ("Mute", None)):
                button = Gtk.Button(label=label)

                def volume(_button, amount=change):
                    action = ["set-volume", "@DEFAULT_AUDIO_SINK@", amount] if amount else [
                        "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle",
                    ]
                    try:
                        run_command(["wpctl", *action])
                        status.set_text(run_command(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"]).strip())
                    except (OSError, subprocess.SubprocessError):
                        status.set_text("No audio output is available.")

                button.connect("clicked", volume)
                audio.pack_start(button, False, False, 0)
            row("Audio output", audio)

        health = Gtk.Label(label=service_health())
        row("Intelligence service", health)
        surface.pack_start(status, False, False, 0)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8, halign=Gtk.Align.END)
        for label, command in (("Log out", ["labwc", "--exit"]), ("Shut down", ["systemctl", "poweroff"])):
            button = Gtk.Button(label=label)

            def end_session(_button, operation=command, label=label):
                confirm = Gtk.MessageDialog(
                    transient_for=window, modal=True, text=f"{label}?", secondary_text="Save open work first.",
                    buttons=Gtk.ButtonsType.OK_CANCEL,
                )
                response = confirm.run()
                confirm.destroy()
                if response == Gtk.ResponseType.OK:
                    try:
                        run_command(operation)
                    except (OSError, subprocess.SubprocessError):
                        status.set_text(f"{label} failed.")

            button.connect("clicked", end_session)
            actions.pack_start(button, False, False, 0)
        surface.pack_end(actions, False, False, 0)
        window.show_all()

    app.connect("activate", activate)
    return app.run([])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for command in ("session", "autostart", "launcher", "settings"):
        sub.add_parser(command)
    open_app = sub.add_parser("open")
    open_app.add_argument("app", choices=[*APPS, "workspaces"])
    activate_app = sub.add_parser("activate")
    activate_app.add_argument("app", choices=APPS)
    args = parser.parse_args()
    try:
        if args.action == "session":
            session()
        elif args.action == "autostart":
            autostart()
        elif args.action == "launcher":
            start_program(["fuzzel", f"--config={DATA / 'fuzzel.ini'}"])
        elif args.action == "settings":
            return control_center()
        elif args.app == "workspaces":
            run_workspace_guide()
        elif args.action == "activate" and focus_application(args.app):
            return 0
        else:
            if args.app == "palette":
                if not shutil.which(APPS["palette"][0]):
                    dialog_message("Intelligence palette unavailable", "Install the neinOS Qt palette package to enable it.")
                    return 1
                os.environ["NEINOS_PALETTE_MATERIAL"] = material(load_settings())
                if os.getenv("WLR_RENDERER") == "pixman":
                    os.environ.setdefault("QT_QUICK_BACKEND", "software")
            start_program(APPS[args.app])
    except (OSError, ImportError) as error:
        print(f"neinos-shell: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
