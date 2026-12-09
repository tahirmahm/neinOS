#!/usr/bin/env python3
"""Launch the neinOS session and its ordinary native applications."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from virtual_output import current_mode, mode_tuple, preferred_mode, remember
from wayfire_session import record_startup, run as run_wayfire

DATA = Path(__file__).resolve().parent
DESIGN = DATA.parent / "neinos-sprint3" / "design"
if not DESIGN.is_dir():
    DESIGN = DATA.parent / "design"

SCALES = ("1", "1.25", "1.5", "1.75", "2")
APPS = {
    "files": ("Files", ("thunar", str(Path.home())), ("thunar", "org.xfce.Thunar")),
    "browser": ("Browser", ("firefox-esr",), ("firefox-esr", "firefox", "org.mozilla.firefox")),
    "terminal": ("Terminal", ("foot",), ("foot",)),
    "searchlight": ("Searchlight", ("neinos-searchlight",), ("org.neinos.Searchlight",)),
    "plugins": ("Plugins", ("neinos-plugins",), ("org.neinos.Plugins",)),
    "palette": ("Intelligence", ("neinos-intelligence",), ("org.neinos.Intelligence", "org.neinos.Palette")),
    "settings": ("Settings", ("neinos-system",), ("org.neinos.Settings",)),
    "editor": ("Editor", ("mousepad",), ("mousepad", "org.xfce.mousepad")),
    "workflows": ("Workflows", ("neinos-workflows",), ("org.neinos.Workflows",)),
}
DEFAULT_PINS = ("files", "browser", "terminal", "searchlight", "settings", "workflows", "plugins")
DARK_DECORATIONS = """
window.active.title.bg.color: #242b31
window.active.label.text.color: #f7f6f1
window.active.border.color: #59656d
window.inactive.title.bg.color: #161b20
window.inactive.label.text.color: #bac3c7
window.inactive.border.color: #3e484e
window.active.button.unpressed.image.color: #f7f6f1
window.inactive.button.unpressed.image.color: #bac3c7
menu.items.bg.color: #242b31
menu.items.text.color: #f7f6f1
menu.items.active.bg.color: #343e47
menu.items.active.text.color: #f7f6f1
osd.bg.color: #242b31
osd.label.text.color: #f7f6f1
osd.border.color: #3e484e
"""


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


def update_dock(update):
    config = config_directory()
    config.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (config / "settings.lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        preferences = load_settings()
        dock = preferences.get("dock")
        if not isinstance(dock, dict):
            dock = {}
        update(dock)
        preferences["dock"] = dock
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=config, delete=False) as out:
            temporary = Path(out.name)
            try:
                json.dump(preferences, out, indent=2)
                out.write("\n")
                out.close()
                temporary.replace(config / "settings.json")
            finally:
                temporary.unlink(missing_ok=True)


def run_command(command):
    return subprocess.run(command, capture_output=True, text=True, timeout=4, check=True).stdout


def command_for(app):
    if app == "files" and shutil.which("thunar"):
        variant = "KernFiles:dark" if load_settings().get("scheme") == "dark" else "KernFiles"
        directories = os.getenv("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
        server = ("GTK_CSD=0",) if os.getenv("NEINOS_SERVER_CONTROLS") == "1" else ()
        return ("env", *server, f"GTK_THEME={variant}",
                f"XDG_DATA_DIRS={DATA / 'file-data'}:{DATA}:{directories}", sys.executable, str(DATA / "thunar_defaults.py"))
    if app == "palette" and not shutil.which("neinos-intelligence"):
        return ("neinos-liquid",)
    return APPS[app][1]


def output_preferences(settings):
    preferences = settings.get("outputs")
    preferences = preferences if isinstance(preferences, dict) else {}
    if not shutil.which("wlr-randr"):
        return
    try:
        screens = json.loads(run_command(["wlr-randr", "--json"]))
        for screen in screens:
            name = screen.get("name")
            target = preferred_mode(screen)
            mode = current_mode(screen)
            if target and target != mode:
                width, height, hz = mode_tuple(target)
                run_command(["wlr-randr", "--output", name, "--mode", f"{width}x{height}@{hz:g}"])
                # Only remember this mode after wlroots has accepted the change.
                for candidate in screen["modes"]:
                    candidate["current"] = candidate is target
                mode = target
            remember(screen)
            try:
                scale = f"{float(preferences.get(name)):g}"
            except (TypeError, ValueError):
                continue
            if not screen.get("enabled") or not mode or scale not in SCALES:
                continue
            width, height = mode.get("width", 0), mode.get("height", 0)
            if screen.get("transform") in ("90", "270", "flipped-90", "flipped-270"):
                width, height = height, width
            if width / float(scale) >= 600 and height / float(scale) >= 450:
                run_command(["wlr-randr", "--output", name, "--scale", str(scale)])
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError) as error:
        print(f"neinos-shell: preferred display scale could not be applied: {error}", file=sys.stderr)


def selected_wallpaper(settings):
    path = settings.get("wallpaper")
    if isinstance(path, str) and Path(path).is_absolute() and Path(path).is_file():
        return Path(path)
    for name in ("kern-alpine.png", "wallpaper.jpg", "wallpaper.png"):
        if (DESIGN / name).is_file():
            return DESIGN / name
    return DATA / "assets/rasp-ridge.png"


def update_decorations(dark):
    configured = os.getenv("NEINOS_MANAGED_LABWC")
    if not configured:
        return False
    target = Path(configured) / "themerc-override"
    contents = (DATA / "labwc/themerc-override").read_text(encoding="utf-8")
    if dark:
        contents += DARK_DECORATIONS
    if target.is_file() and target.read_text(encoding="utf-8") == contents:
        return False
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent, delete=False) as out:
        temporary = Path(out.name)
        try:
            out.write(contents)
            out.close()
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
    return True


def autostart():
    if os.getenv("NEINOS_SERVER_CONTROLS") == "1":
        subprocess.Popen([sys.executable, str(DATA / "thunar_defaults.py"), "--prepare-decoration"],
                         stdin=subprocess.DEVNULL)
    settings = load_settings()
    output_preferences(settings)
    if os.getenv("DBUS_SESSION_BUS_ADDRESS") and shutil.which("dbus-update-activation-environment"):
        variables = ["WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "NEINOS_COMPOSITOR", "WAYFIRE_SOCKET"]
        subprocess.run(["dbus-update-activation-environment", "--systemd",
                        *[variable for variable in variables if variable in os.environ]], check=False)
    if shutil.which("mako"):
        subprocess.Popen(["mako", "--config", str(DATA / "mako.ini")], stdin=subprocess.DEVNULL)
    panel = subprocess.Popen([sys.executable, str(DATA / "desktop.py")], stdin=subprocess.DEVNULL)
    try:
        status = panel.wait(timeout=0.55)
        if status:
            if os.getenv("NEINOS_WAYFIRE_READY"):
                Path(os.environ["NEINOS_WAYFIRE_READY"]).with_name("failed").touch(mode=0o600)
                return
            print("neinos-shell: using the fallback Wayland panel", file=sys.stderr)
            if shutil.which("swaybg"):
                subprocess.Popen(["swaybg", "-i", str(selected_wallpaper(settings)), "-m", "fill"], stdin=subprocess.DEVNULL)
            if shutil.which("waybar"):
                subprocess.Popen(["waybar", "-c", str(DATA / "waybar/config.json"),
                                  "-s", str(DATA / "waybar/style.css")], stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        pass
    ready = Path("/usr/lib/neinos/delta-session-ready")
    if os.access(ready, os.X_OK):
        subprocess.run([str(ready)], check=False)


def session():
    os.environ.update(XDG_CURRENT_DESKTOP="neinOS", XDG_SESSION_DESKTOP="neinos", XDG_SESSION_TYPE="wayland",
                      NEINOS_COMPOSITOR="labwc")
    data_dirs = os.getenv("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    os.environ["XDG_DATA_DIRS"] = f"{DATA}:{data_dirs}"
    os.environ.setdefault("MOZ_ENABLE_WAYLAND", "1")
    user_config = config_directory() / "labwc"
    os.environ.pop("NEINOS_MANAGED_LABWC", None)
    if (user_config / "rc.xml").is_file():
        record_startup("Starting labwc with the existing user configuration.")
        selected = user_config
    else:
        settings = load_settings()
        status = run_wayfire(settings, DATA / "wayfire/wayfire.ini")
        if status is not None:
            return status
        selected = DATA / "labwc"
        if os.getenv("XDG_RUNTIME_DIR"):
            selected = Path(os.environ["XDG_RUNTIME_DIR"]) / "neinos-shell/labwc"
            selected.mkdir(mode=0o700, parents=True, exist_ok=True)
            for name in ("rc.xml", "menu.xml", "autostart"):
                shutil.copy2(DATA / "labwc" / name, selected / name)
            os.environ["NEINOS_MANAGED_LABWC"] = str(selected)
            update_decorations(settings.get("scheme") == "dark")
    os.execvp("labwc", ["labwc", "-C", str(selected)])


def focus_application(app):
    if not shutil.which("wlrctl"):
        return False
    try:
        run_command(["wlrctl", "toplevel", "focus", *[f"app_id:{name}" for name in APPS[app][2]]])
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def launcher_command():
    command = ("fuzzel", f"--config={DATA / 'fuzzel.ini'}")
    if load_settings().get("scheme") == "dark":
        command += ("--background-color=242b31ff", "--text-color=f7f6f1ff", "--prompt-color=bac3c7ff",
                    "--match-color=8cc6f7ff", "--selection-color=343e47ff", "--selection-text-color=f7f6f1ff",
                    "--selection-match-color=8cc6f7ff", "--border-color=3e484eff")
    return command


def lock_session():
    if not shutil.which("swaylock"):
        raise OSError("Install swaylock to lock this session.")
    try:
        fields = run_command(["passwd", "-S"]).split()
    except (OSError, subprocess.SubprocessError):
        fields = []
    if len(fields) < 2 or fields[1] != "P":
        message = "Set a local password using account setup on Ctrl+Alt+F2, then return with Ctrl+Alt+F1."
        try:
            from gi.repository import Gio, GLib
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            bus.call_sync("org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                          "org.freedesktop.Notifications", "Notify",
                          GLib.Variant("(susssasa{sv}i)", ("neinOS", 0, "system-lock-screen",
                                       "Screen lock needs a password", message, [], {}, 9000)),
                          None, Gio.DBusCallFlags.NONE, 1500, None)
        except (ImportError, RuntimeError):
            pass
        except Exception as error:
            print(f"neinos-shell: lock notification unavailable ({error})", file=sys.stderr)
        raise OSError(message)
    surface = selected_wallpaper(load_settings())
    os.execvp("swaylock", ["swaylock", "--image", str(surface), "--scaling", "fill",
                          "--indicator-idle-visible", "--indicator-radius", "48", "--indicator-thickness", "3",
                          "--font", "Inter", "--inside-color", "f4f4f6ed", "--ring-color", "ffd200ff",
                          "--text-color", "0b0b0bff", "--key-hl-color", "0b0b0bff", "--show-failed-attempts"])


def overview():
    if os.getenv("NEINOS_COMPOSITOR") == "wayfire":
        from wayfire_ipc import request
        try:
            request("scale/toggle_all", {})
            return
        except (OSError, ValueError, EOFError, KeyError) as error:
            record_startup(f"Opening the native window list because the Wayfire overview is unavailable ({error}).")
    os.execvp(sys.executable, (sys.executable, str(DATA / "desktop.py"), "overview"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for command in ("session", "autostart", "launcher", "settings", "control", "workspaces", "lock"):
        sub.add_parser(command)
    for action in ("open", "activate"):
        sub.add_parser(action).add_argument("app", choices=[*APPS, "workspaces"])
    args = parser.parse_args()
    try:
        if args.action == "session":
            return session()
        elif args.action == "autostart":
            autostart()
        elif args.action == "lock":
            lock_session()
        elif args.action == "launcher":
            os.execvp("fuzzel", launcher_command())
        elif args.action in ("settings", "control"):
            os.execvp("neinos-system", ("neinos-system", "control") if args.action == "control" else ("neinos-system",))
        elif args.action == "workspaces" or args.app == "workspaces":
            overview()
        elif args.action != "activate" or not focus_application(args.app):
            command = command_for(args.app)
            os.execvp(command[0], command)
    except OSError as error:
        print(f"neinos-shell: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
