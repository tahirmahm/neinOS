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

DATA = Path(__file__).resolve().parent
DESIGN = DATA.parent / "neinos-sprint3" / "design"
if not DESIGN.is_dir():
    DESIGN = DATA.parent / "design"

SCALES = ("1", "1.25", "1.5", "1.75", "2")
APPS = {
    "files": ("Files", ("thunar", str(Path.home())), ("thunar", "org.xfce.Thunar")),
    "browser": ("Browser", ("firefox-esr",), ("firefox-esr", "firefox", "org.mozilla.firefox")),
    "terminal": ("Terminal", ("foot",), ("foot",)),
    "palette": ("Intelligence", ("neinos-intelligence",), ("org.neinos.Intelligence", "org.neinos.Palette")),
    "settings": ("Settings", ("neinos-system",), ("org.neinos.Settings",)),
    "editor": ("Editor", ("mousepad",), ("mousepad", "org.xfce.mousepad")),
    "workflows": ("Workflows", ("neinos-workflows",), ("org.neinos.Workflows",)),
}
DEFAULT_PINS = ("files", "browser", "terminal", "palette", "settings")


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
    if app == "palette" and not shutil.which("neinos-intelligence"):
        return ("neinos-liquid",)
    return APPS[app][1]


def output_preferences(settings):
    preferences = settings.get("outputs")
    if not isinstance(preferences, dict) or not preferences or not shutil.which("wlr-randr"):
        return
    try:
        screens = json.loads(run_command(["wlr-randr", "--json"]))
        for screen in screens:
            name = screen.get("name")
            scale = preferences.get(name)
            if not screen.get("enabled") or scale is None or str(scale) not in SCALES:
                continue
            mode = next((mode for mode in screen["modes"] if mode.get("current")), {})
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
    for name in ("wallpaper.jpg", "wallpaper.png"):
        if (DESIGN / name).is_file():
            return DESIGN / name
    return DATA / "assets/rasp-ridge.png"


def autostart():
    settings = load_settings()
    output_preferences(settings)
    if os.getenv("DBUS_SESSION_BUS_ADDRESS") and shutil.which("dbus-update-activation-environment"):
        variables = ["WAYLAND_DISPLAY", "DISPLAY", "XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE", "NEINOS_COMPOSITOR"]
        subprocess.run(["dbus-update-activation-environment", "--systemd",
                        *[variable for variable in variables if variable in os.environ]], check=False)
    for command in (("swaybg", "-i", str(selected_wallpaper(settings)), "-m", "fill"),
                    ("mako", "--config", str(DATA / "mako.ini"))):
        if shutil.which(command[0]):
            subprocess.Popen(command, stdin=subprocess.DEVNULL)
    panel = subprocess.Popen([sys.executable, str(DATA / "desktop.py")], stdin=subprocess.DEVNULL)
    try:
        status = panel.wait(timeout=0.55)
        if status and shutil.which("waybar"):
            print("neinos-shell: using the fallback Wayland panel", file=sys.stderr)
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
    os.environ.setdefault("MOZ_ENABLE_WAYLAND", "1")
    user_config = config_directory() / "labwc"
    selected = user_config if (user_config / "rc.xml").is_file() else DATA / "labwc"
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
    return ("fuzzel", f"--config={DATA / 'fuzzel.ini'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for command in ("session", "autostart", "launcher", "settings", "control", "workspaces"):
        sub.add_parser(command)
    for action in ("open", "activate"):
        sub.add_parser(action).add_argument("app", choices=[*APPS, "workspaces"])
    args = parser.parse_args()
    try:
        if args.action == "session":
            session()
        elif args.action == "autostart":
            autostart()
        elif args.action == "launcher":
            os.execvp("fuzzel", launcher_command())
        elif args.action in ("settings", "control"):
            os.execvp("neinos-system", ("neinos-system", "control") if args.action == "control" else ("neinos-system",))
        elif args.action == "workspaces" or args.app == "workspaces":
            os.execvp(sys.executable, (sys.executable, str(DATA / "desktop.py"), "overview"))
        elif args.action != "activate" or not focus_application(args.app):
            command = command_for(args.app)
            os.execvp(command[0], command)
    except OSError as error:
        print(f"neinos-shell: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
