#!/usr/bin/env python3
"""Lightweight native Wayland menu bar and dock for neinOS."""
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell as Layer

from shell import (APPS, DATA, DEFAULT_PINS, DESIGN, command_for, config_directory,
                   launcher_command, load_settings, selected_wallpaper, update_decorations, update_dock)

GLib.set_prgname("org.neinos.Desktop")
MATCH_ID = re.compile(r"[A-Za-z0-9._-]{1,128}\Z")
DRAG_TARGET = Gtk.TargetEntry.new("application/x-neinos-dock-item", Gtk.TargetFlags.SAME_APP, 0)

PALETTES = {
    "light": dict(surface="#FBFAF7", ink="#181D20", dim="#525D63", edge="#D8DBD8", hover="#EEEFEA", pressed="#E3E7E1", focus="#276A9B"),
    "dark": dict(surface="#242B31", ink="#F7F6F1", dim="#BAC3C7", edge="#3E484E", hover="#333E45", pressed="#404D55", focus="#89BCE2"),
}
try:
    TOKENS = json.loads((DESIGN / "tokens.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    TOKENS = {}
for scheme, colors in PALETTES.items():
    portable = TOKENS.get(scheme, {})
    for own, common in (("surface", "surface"), ("ink", "text"), ("dim", "secondary"), ("edge", "divider"),
                        ("hover", "hover"), ("pressed", "pressed"), ("focus", "focus")):
        value = portable.get(common)
        if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
            colors[own] = value
FALLBACK_ICONS = {
    "launcher": "view-app-grid-symbolic", "audio": "audio-volume-medium-symbolic",
    "network": "network-wired-symbolic", "agents": "applications-system-symbolic",
    "power": "battery-good-symbolic", "workspace": "view-grid-symbolic",
    "workflow": "document-properties-symbolic", "editor": "accessories-text-editor-symbolic",
    "terminal": "utilities-terminal-symbolic", "settings": "preferences-system-symbolic",
    "browser": "web-browser-symbolic", "files": "folder-symbolic", "intelligence": "system-search-symbolic",
}


def start(command):
    try:
        return subprocess.Popen(command, stdin=subprocess.DEVNULL)
    except OSError as error:
        print(f"neinos-desktop: could not open {command[0]}: {error}", file=sys.stderr)


def query(command, callback, timeout=3):
    try:
        process = Gio.Subprocess.new(command, Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
    except GLib.Error:
        callback(None)
        return
    finished = False

    def limit():
        if not finished:
            process.force_exit()
        return GLib.SOURCE_REMOVE

    def done(subprocess_result, result):
        nonlocal finished
        finished = True
        try:
            _, stdout, _ = subprocess_result.communicate_utf8_finish(result)
            success = subprocess_result.get_successful()
        except GLib.Error:
            success, stdout = False, None
        callback(stdout if success else None)

    GLib.timeout_add_seconds(timeout, limit)
    process.communicate_utf8_async(None, None, done)


def parse_windows(output):
    windows = []
    for line in (output or "").splitlines():
        app_id, separator, title = line.partition(": ")
        if separator and MATCH_ID.fullmatch(app_id):
            windows.append((app_id, title[:180]))
    return windows


def matching(windows, app):
    ids = {app_id.lower() for app_id in APPS[app][2]}
    return [window for window in windows if window[0].lower() in ids]


def select_window(window, action="focus"):
    app_id, title = window
    command = ["wlrctl", "toplevel", action, f"app_id:{app_id}"]
    if title:
        command.append(f"title:{title}")
    start(command)


def icon(name, dark, size=22):
    face = "light" if dark else "dark"
    for candidate in (DESIGN / "icons" / f"{name}-{face}.svg",
                      DATA / "assets" / (f"mark-{face}.svg" if name in ("mark", "intelligence") else f"{name}.svg")):
        if not candidate.is_file():
            continue
        try:
            if dark and candidate.parent == DATA / "assets" and name not in ("mark", "intelligence"):
                data = candidate.read_text(encoding="utf-8").replace("#101114", PALETTES["dark"]["ink"])
                loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
                loader.set_size(size, size)
                loader.write(data.encode())
                loader.close()
                return Gtk.Image.new_from_pixbuf(loader.get_pixbuf())
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidate), size, size, True)
            return Gtk.Image.new_from_pixbuf(pixbuf)
        except (OSError, GLib.Error):
            pass
    fallback = Gtk.Image.new_from_icon_name(FALLBACK_ICONS.get(name, "applications-system-symbolic"), Gtk.IconSize.MENU)
    fallback.set_pixel_size(size)
    return fallback


def dock_icon(app, dark, size):
    path = DATA / "assets" / "dock" / f"{app}.svg"
    if app == "browser":
        # Load the browser's own full-colour app icon even with the symbolic shell theme.
        for directory in GLib.get_system_data_dirs():
            browser = Path(directory) / "icons/hicolor/128x128/apps/firefox-esr.png"
            if browser.is_file():
                path = browser
                break
    if not path.is_file():
        name = "intelligence" if app == "palette" else app
        path = DESIGN / "icons" / f"{name}-{'light' if dark else 'dark'}.svg"
        if not path.is_file():
            path = DATA / "assets" / f"{name}.svg"
    image = Gtk.Image.new_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(str(path))), Gtk.IconSize.DIALOG)
    image.set_pixel_size(size)
    return image


def enable_magnification(button, picture, resting_size, hover_size):
    # The button reserves its maximum footprint. Neighbours, hit targets and
    # compositor blur bounds stay stationary as the icon follows the frame clock.
    animation = None

    def resize(widget, event, target):
        nonlocal animation
        if event.detail == Gdk.NotifyType.INFERIOR:
            return Gdk.EVENT_PROPAGATE
        if animation is not None:
            widget.remove_tick_callback(animation)
            animation = None
        initial = picture.get_pixel_size()
        if initial == target:
            return Gdk.EVENT_PROPAGATE
        began = widget.get_frame_clock().get_frame_time()

        def advance(_widget, clock):
            nonlocal animation
            progress = min(1.0, max(0.0, (clock.get_frame_time() - began) / 140_000))
            eased = 1 - (1 - progress) ** 3
            picture.set_pixel_size(round(initial + (target - initial) * eased))
            if progress < 1:
                return GLib.SOURCE_CONTINUE
            animation = None
            return GLib.SOURCE_REMOVE

        animation = widget.add_tick_callback(advance)
        return Gdk.EVENT_PROPAGATE

    button.connect("enter-notify-event", resize, hover_size)
    button.connect("leave-notify-event", resize, resting_size)


def accessible_button(name, callback):
    button = Gtk.Button()
    set_button_label(button, name)
    button.tooltip_blocked = False
    button.set_has_tooltip(True)
    button.add_events(Gdk.EventMask.LEAVE_NOTIFY_MASK)

    def show_tooltip(widget, _x, _y, keyboard, tooltip):
        if widget.tooltip_blocked and not keyboard:
            return False
        tooltip.set_text(widget.tooltip_label)
        return True

    def clicked(widget):
        widget.tooltip_blocked = True
        widget.trigger_tooltip_query()
        callback()

    def leave(widget, _event):
        widget.tooltip_blocked = False
        return Gdk.EVENT_PROPAGATE

    button.connect("query-tooltip", show_tooltip)
    button.connect("leave-notify-event", leave)
    button.connect("clicked", clicked)
    return button


def set_button_label(button, name):
    button.tooltip_label = name
    button.get_accessible().set_name(name)


def base_window(namespace, edge, layer=Layer.Layer.TOP):
    window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    window.set_title(namespace)
    window.set_decorated(False)
    window.set_resizable(False)
    window.get_style_context().add_class("shell")
    visual = window.get_screen().get_rgba_visual()
    if visual:
        window.set_visual(visual)
    Layer.init_for_window(window)
    Layer.set_namespace(window, namespace)
    Layer.set_layer(window, layer)
    Layer.set_anchor(window, edge, True)
    if hasattr(Layer.KeyboardMode, "ON_DEMAND"):
        Layer.set_keyboard_mode(window, Layer.KeyboardMode.ON_DEMAND)
    return window


def tray_art(width, height, palette, translucent, filtered, dark):
    inset = 1
    radius = min(22, min(width, height) / 2 - 2)
    centers = ((width - radius - inset, radius + inset), (width - radius - inset, height - radius - inset),
               (radius + inset, height - radius - inset), (radius + inset, radius + inset))

    def curve(value):
        return math.copysign(abs(value) ** 0.78, value) * radius

    points = []
    for corner, (x, y) in enumerate(centers):
        for step in range(25):
            angle = (corner - 1 + step / 24) * math.pi / 2
            points.append(f"{x + curve(math.cos(angle)):.3f},{y + curve(math.sin(angle)):.3f}")
    top, bottom = ("#3a4146", "#24292e") if dark else ("#f8f6f0", "#dddcd5")
    top_alpha, bottom_alpha, rim_alpha = (.83, .77, .88) if translucent else (1, 1, 1)
    if filtered:
        top, bottom = ("#30363c", "#171b20") if dark else ("#fffdf5", "#e7e5df")
        top_alpha, bottom_alpha, rim_alpha = (.71, .66, .32) if dark else (.56, .42, .78)
    data = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
            f'<defs><linearGradient id="tray" x2="0" y2="1" gradientUnits="objectBoundingBox">'
            f'<stop stop-color="{top}" stop-opacity="{top_alpha}"/>'
            f'<stop offset="1" stop-color="{bottom}" stop-opacity="{bottom_alpha}"/>'
            '</linearGradient></defs>'
            f'<polygon points="{" ".join(points)}" fill="url(#tray)" stroke="{palette["surface"]}" stroke-opacity="{rim_alpha}"/>'
            '</svg>')
    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
        loader.write(data.encode())
        loader.close()
        return Gtk.Image.new_from_pixbuf(loader.get_pixbuf())
    except GLib.Error:
        fallback = Gtk.EventBox()
        fallback.get_style_context().add_class("tray-fallback")
        fallback.set_size_request(width, height)
        return fallback


def menu_for(anchor, entries, event=None):
    menu = Gtk.Menu()
    for label, action in entries:
        if label is None:
            menu.append(Gtk.SeparatorMenuItem())
            continue
        item = Gtk.MenuItem(label=label)
        if action:
            item.connect("activate", lambda _item, callback=action: callback())
        else:
            item.set_sensitive(False)
        menu.append(item)
    menu.show_all()
    if event:
        menu.popup_at_pointer(event)
    else:
        menu.popup_at_widget(anchor, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
    return menu


def workspace_options():
    return [
        (f"Workspace {index}", lambda value=index: start(("wlrctl", "keyboard", "type", str(value), "modifiers", "SUPER")))
        for index in range(1, 4)
    ]


def display_label(window):
    title = window[1] or window[0]
    return title if len(title) <= 68 else f"{title[:65]}…"


class Desktop:
    def __init__(self):
        self.bar = base_window("neinos-panel", Layer.Edge.TOP)
        for edge in (Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(self.bar, edge, True)
        Layer.auto_exclusive_zone_enable(self.bar)
        # Reserve the work area while allowing a mis-sized application window
        # to keep its own controls reachable during an output scale change.
        self.dock = base_window("neinos-dock", Layer.Edge.BOTTOM, Layer.Layer.BOTTOM)
        Layer.set_margin(self.dock, Layer.Edge.BOTTOM, 8)
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.windows = []
        self.preferences = {}
        self.wayfire = os.getenv("NEINOS_COMPOSITOR") == "wayfire" and bool(os.getenv("WAYFIRE_SOCKET"))
        self.material = None
        self.filtered = False
        if self.wayfire:
            from wayfire_ipc import MaterialController
            self.material_controller = MaterialController(lambda profile, active: GLib.idle_add(self.apply_filter, profile, active))
        self.buttons = {}
        self.status = {}
        self.active_query = False
        self.current_app = None
        self.launching = set()
        self.wallpaper = None
        self.wallpaper_process = None
        self.menu = None
        self.hide_timer = None
        self.dock.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.dock.connect("enter-notify-event", self.on_dock_enter)
        self.dock.connect("leave-notify-event", self.on_dock_leave)
        self.apply_preferences(force=True)
        self.bar.get_screen().connect("size-changed", self.screen_changed)
        self.bar.show()
        self.dock.show()
        config = config_directory()
        config.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.monitor = Gio.File.new_for_path(str(config)).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
        self.monitor.connect("changed", self.on_config_changed)
        self.read_windows()
        self.read_status()
        GLib.timeout_add_seconds(2, self.read_windows)
        GLib.timeout_add_seconds(8, self.read_status)
        GLib.timeout_add_seconds(10, self.set_clock)
        if self.wayfire:
            from wayfire_ipc import start_placement
            start_placement()
            GLib.timeout_add(100, self.report_wayfire_ready)
        print("neinos-desktop: Wayland bar and dock are ready", flush=True)

    def report_wayfire_ready(self):
        if not (self.bar.get_mapped() and (self.dock.get_mapped() or not self.displayed_apps())):
            return GLib.SOURCE_CONTINUE
        marker = os.getenv("NEINOS_WAYFIRE_READY")
        if marker:
            Path(marker).touch(mode=0o600)
        return GLib.SOURCE_REMOVE

    def screen_changed(self, _screen):
        self.apply_preferences(force=True)
        def save_modes(output):
            from virtual_output import remember
            try:
                for screen in json.loads(output):
                    remember(screen)
            except (TypeError, ValueError, KeyError):
                return
        if shutil.which("wlr-randr"):
            query(("wlr-randr", "--json"), save_modes)

    def apply_filter(self, profile, active):
        if self.material == profile and self.filtered != active:
            self.filtered = active
            from wayfire_session import record_startup
            record_startup(f"Native shell filtered tint {'enabled' if active else 'disabled'} for {profile}.")
            self.apply_preferences(force=True)
        return GLib.SOURCE_REMOVE

    def on_config_changed(self, _watch, old, new, _event):
        if any(path and path.get_basename() == "settings.json" for path in (old, new)):
            self.apply_preferences()

    def apply_preferences(self, force=False):
        settings = load_settings()
        self.sync_wallpaper(selected_wallpaper(settings))
        dock = settings.get("dock")
        dock = dock if isinstance(dock, dict) else {}
        wanted = dock.get("pins", DEFAULT_PINS)
        if not isinstance(wanted, (list, tuple)):
            wanted = DEFAULT_PINS
        pins = list(dict.fromkeys(app for app in wanted if isinstance(app, str) and app in APPS))
        # GTK sizes are already logical pixels at the compositor’s output scale.
        default_size = 42
        size = dock.get("size", default_size)
        size = max(40, min(72, size)) if type(size) is int else default_size
        gap = dock.get("spacing", max(6, min(8, round(size / 6))))
        gap = max(4, min(20, gap)) if type(gap) is int else 8
        position = dock.get("position", "center")
        scheme = settings.get("scheme", "system")
        system_dark = Gtk.Settings.get_default().get_property("gtk-application-prefer-dark-theme")
        dark = scheme == "dark" or (scheme == "system" and system_dark)
        profile = settings.get("appearance", "Auto")
        if self.wayfire and self.material != profile:
            self.filtered = False
            self.material = profile
            self.material_controller.select(profile)
        chrome_alpha = profile in ("Auto", "Translucent") or (self.wayfire and profile in ("Frost", "Liquid"))
        current = (pins, size, gap, position, dark, bool(settings.get("reducedMotion")), chrome_alpha,
                   dock.get("magnify") is not False, dock.get("autoHide") is True)
        if not force and current == self.preferences:
            return
        self.preferences = current
        (self.pins, self.size, self.gap, self.position, self.dark, self.quiet, self.chrome_alpha,
         self.magnify, self.auto_hide) = current
        self.palette = PALETTES["dark" if self.dark else "light"]
        try:
            if update_decorations(self.dark):
                start(("labwc", "--reconfigure"))
        except OSError as error:
            print(f"neinos-desktop: could not refresh window decorations: {error}", file=sys.stderr)
        self.apply_css()
        self.build_bar()
        self.build_dock()

    def sync_wallpaper(self, path):
        if self.wallpaper == path or not shutil.which("swaybg"):
            return
        process = start(("swaybg", "-i", str(path), "-m", "fill"))
        if process:
            old = self.wallpaper_process
            self.wallpaper, self.wallpaper_process = path, process
            if old:
                old.terminate()

    def apply_css(self):
        c = self.palette
        hover_ms = TOKENS.get("hoverDurationMs", 100)
        hover_ms = min(180, max(0, hover_ms)) if type(hover_ms) is int else 100
        duration = f"{0 if self.quiet else hover_ms}ms"
        surface = c["surface"]
        edge = c["edge"]
        menu_alpha = .76 if self.filtered else .90 if self.chrome_alpha else 1
        css = f'''
        .shell {{ background-color: transparent; color: {c["ink"]}; font-family: Inter, "DejaVu Sans", sans-serif; }}
        .menu-bar {{ background-color: alpha({c["surface"]}, {menu_alpha}); border-bottom: 1px solid alpha({edge}, .72); }}
        .menu-bar button, .dock-strip button {{
            background: transparent; border: 0; border-radius: 10px; color: {c["ink"]};
            padding: 0; min-height: 0; min-width: 0; box-shadow: none; text-shadow: none;
            transition: background-color {duration};
        }}
        .menu-bar button:hover, .dock-strip button:hover {{ background-color: {c["hover"]}; }}
        .menu-bar button:active, .dock-strip button:active {{ background-color: {c["pressed"]}; }}
        .menu-bar button:focus, .dock-strip button:focus {{ box-shadow: inset 0 0 0 2px {c["focus"]}; }}
        .menu-bar button:disabled, .dock-strip button:disabled {{ opacity: .46; }}
        .menu-bar .menu-title {{ padding: 0 6px; font-size: 12px; }}
        .dock-strip button {{ border-radius: 10px; }}
        .dock-strip button:hover {{ background-color: alpha({surface}, .25); }}
        .dock-strip button:active {{ background-color: alpha({c["ink"]}, .16); }}
        .dock-strip button.command-tile:active {{ background-color: #E8BF00; }}
        .brand {{ font-size: 13px; font-weight: 700; color: {c["ink"]}; }}
        .app-context {{ padding: 0 5px; color: {c["dim"]}; font-size: 12px; }}
        .clock {{ padding: 0 8px; color: {c["ink"]}; font-size: 12px; font-weight: 500; }}
        .running-dot {{ border-radius: 4px; background-color: transparent; }}
        .running-dot.active {{ background-color: {c["ink"]}; }}
        .tray-fallback {{ background-color: {c["surface"]}; border: 1px solid {c["edge"]}; border-radius: 28px; }}
        menu {{ padding: 6px; background-color: {c["surface"]}; border-color: {c["edge"]}; }}
        menuitem {{ padding: 4px 10px; min-height: 20px; font-size: 12px; color: {c["ink"]}; border-radius: 8px; }}
        menuitem:hover {{ background-color: {c["hover"]}; }}
        '''
        self.css.load_from_data(css.encode())

    def bar_button(self, pictogram, label, command, size=16):
        button = accessible_button(label, command)
        button.set_size_request(29, 26)
        button.add(icon(pictogram, self.dark, size))
        return button

    def build_bar(self):
        if self.bar.get_child():
            self.bar.get_child().destroy()
        strip = Gtk.Box(spacing=3)
        strip.get_style_context().add_class("menu-bar")
        strip.set_size_request(-1, 27)
        left = Gtk.Box(spacing=1, margin_start=7, valign=Gtk.Align.CENTER)
        right = Gtk.Box(spacing=1, margin_end=3, valign=Gtk.Align.CENTER)
        strip.pack_start(left, False, False, 0)
        strip.pack_end(right, False, False, 0)
        brand = accessible_button("neinOS system menu", lambda: self.open_system_menu(brand))
        lockup = Gtk.Box(spacing=5, margin_start=5, margin_end=7)
        lockup.pack_start(icon("mark", self.dark, 16), False, False, 0)
        wordmark = Gtk.Label(label="neinOS")
        wordmark.get_style_context().add_class("brand")
        lockup.pack_start(wordmark, False, False, 0)
        brand.add(lockup)
        brand.set_size_request(-1, 26)
        left.pack_start(brand, False, False, 0)
        def add_menu(title, populate):
            button = accessible_button(title, lambda: populate(button))
            button.set_label(title)
            button.get_style_context().add_class("menu-title")
            left.pack_start(button, False, False, 0)

        def file_menu(button):
            self.menu = menu_for(button, [
                ("Files", lambda: start(command_for("files"))),
                ("New terminal", lambda: start(command_for("terminal"))),
            ])

        def kern_menu(button):
            self.menu = menu_for(button, [
                ("Searchlight", lambda: start(command_for("searchlight"))),
                ("Objectives", lambda: start(("neinos-searchlight", "objects"))),
                ("Model manager", lambda: start(("neinos-searchlight", "models"))),
                ("Intelligence", lambda: start(command_for("palette"))),
                ("Workflows", lambda: start(command_for("workflows"))),
            ])

        add_menu("File", file_menu)
        add_menu("Intelligence", kern_menu)
        add_menu("Window", self.open_overview)
        right.pack_start(self.bar_button("search", "Searchlight", lambda: start(command_for("searchlight"))), False, False, 0)
        right.pack_start(self.bar_button("launcher", "Applications", lambda: start(launcher_command())), False, False, 0)
        self.context_label = Gtk.Label()
        self.context_label.get_style_context().add_class("app-context")
        left.pack_start(self.context_label, False, False, 0)

        self.status_buttons = {}
        for name, label in (("agents", "Active agents"), ("network", "Network"), ("audio", "Sound"), ("power", "Power")):
            command = ("neinos-intelligence", "agents") if name == "agents" else ("neinos-system", "control")
            button = self.bar_button(name, label, lambda argv=command: start(argv))
            right.pack_start(button, False, False, 0)
            self.status_buttons[name] = button
        control = self.bar_button("settings", "Control Centre", lambda: start(("neinos-system", "control")))
        control.set_sensitive(bool(shutil.which("neinos-system")))
        right.pack_start(control, False, False, 0)
        self.clock = Gtk.Label()
        self.clock.get_style_context().add_class("clock")
        right.pack_start(self.clock, False, False, 0)
        self.bar.add(strip)
        strip.show_all()
        for name in self.status_buttons:
            self.set_status(name, self.status.get(name))
        self.set_app_context(self.current_app)
        self.set_clock()

    def set_app_context(self, app):
        self.current_app = app
        if app:
            self.context_label.set_text(APPS[app][0])
            self.context_label.show()
        else:
            self.context_label.hide()

    def set_clock(self):
        self.clock.set_text(datetime.now().strftime("%a %d %b  %H:%M"))
        return GLib.SOURCE_CONTINUE

    def set_status(self, name, label):
        self.status[name] = label
        button = self.status_buttons[name]
        if label:
            set_button_label(button, label)
            button.show()
        else:
            button.hide()

    def read_status(self):
        if shutil.which("nmcli"):
            network = {"full": "Network connected", "limited": "Network limited", "none": "Network offline",
                       "portal": "Network sign-in required", "unknown": "Network state unavailable"}
            query(("nmcli", "-t", "-f", "CONNECTIVITY", "general"),
                  lambda result: self.set_status("network", network.get(result.strip()) if result else None))
        if shutil.which("wpctl"):
            def audio(result):
                match = re.fullmatch(r"Volume: ([0-9.]+)( \[MUTED\])?", result.strip()) if result else None
                label = ("Sound muted" if match[2] else f"Sound {float(match[1]):.0%}") if match else None
                self.set_status("audio", label)
            query(("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"), audio)
        if shutil.which("neinosctl"):
            def agents(result):
                try:
                    runs = json.loads(result or "{}").get("result", {}).get("runs", [])
                    count = sum(run.get("state") in {"running", "awaiting_approval", "committing"} for run in runs)
                except (ValueError, AttributeError, TypeError):
                    count = 0
                self.set_status("agents", f"Active agents: {count}" if count else None)
            query(("neinosctl", "agents.list", "{}"), agents)
        label = None
        for supply in Path("/sys/class/power_supply").glob("*"):
            try:
                if (supply / "type").read_text().strip() == "Battery":
                    capacity = int((supply / "capacity").read_text().strip())
                    label = f"Battery {capacity}%"
                    break
            except (OSError, ValueError):
                continue
        self.set_status("power", label)
        return GLib.SOURCE_CONTINUE

    def open_system_menu(self, button):
        entries = [("Searchlight", lambda: start(command_for("searchlight"))),
                   ("Applications", lambda: start(launcher_command())),
                   ("Open Files", lambda: start(command_for("files"))),
                   ("Workspaces and windows", lambda: self.open_overview(button))]
        if shutil.which("neinos-system"):
            entries.extend(((None, None), ("System Settings", lambda: start(command_for("settings"))),
                            ("Control Centre", lambda: start(("neinos-system", "control")))))
        if shutil.which("swaylock"):
            entries.append(("Lock Screen", lambda: start(("neinos-shell", "lock"))))
        if shutil.which("neinos-workflows"):
            entries.append(("Workflows", lambda: start(command_for("workflows"))))
        self.menu = menu_for(button, entries)

    def open_overview(self, button):
        entries = workspace_options()
        if self.wayfire:
            entries.insert(0, ("Window Overview", lambda: start(("neinos-shell", "workspaces"))))
        if self.windows:
            entries.append((None, None))
            entries.extend((display_label(window), lambda selected=window: select_window(selected)) for window in self.windows[:13])
        self.menu = menu_for(button, entries)

    def displayed_apps(self):
        running = [app for app in APPS if app not in self.pins and matching(self.windows, app)]
        return self.pins + running[:3]

    def read_windows(self):
        if self.active_query or not shutil.which("wlrctl"):
            return GLib.SOURCE_CONTINUE
        self.active_query = True

        def refresh(output):
            self.active_query = False
            before = self.displayed_apps()
            self.windows = parse_windows(output)
            if before != self.displayed_apps():
                self.build_dock()
            else:
                self.update_indicators()
            if self.windows:
                query(("wlrctl", "toplevel", "list", "state:active"), self.refresh_app_context, 2)
            else:
                self.set_app_context(None)

        query(("wlrctl", "toplevel", "list"), refresh, 2)
        return GLib.SOURCE_CONTINUE

    def refresh_app_context(self, output):
        active = parse_windows(output)
        app = next((name for name in APPS if matching(active, name)), None) if len(active) == 1 else None
        self.set_app_context(app)

    def build_dock(self):
        if self.dock.get_child():
            self.dock.get_child().destroy()
        self.buttons = {}
        apps = self.displayed_apps()
        if not apps:
            self.dock.hide()
            return
        at_left = self.position == "left"
        at_right = self.position == "right"
        Layer.set_anchor(self.dock, Layer.Edge.LEFT, at_left)
        Layer.set_anchor(self.dock, Layer.Edge.RIGHT, at_right)
        Layer.set_margin(self.dock, Layer.Edge.LEFT, 16 if at_left else 0)
        Layer.set_margin(self.dock, Layer.Edge.RIGHT, 16 if at_right else 0)
        display = self.dock.get_display().get_monitor(0).get_geometry()
        # On compact outputs a scale-confirmation dialog can extend below the
        # work area. Keep its confirmation controls above the dock in that case.
        if self.wayfire:
            Layer.set_layer(self.dock, Layer.Layer.TOP if display.height >= 650 else Layer.Layer.BOTTOM)
        display_width = display.width
        gap = self.gap if len(apps) * (self.size + self.gap) + 60 <= display_width else 4
        size = min(self.size, max(32, (display_width - 56 - gap * (len(apps) - 1)) // len(apps)))
        # Include the inter-icon gap in the hit target to allow a small smooth
        # zoom without relayout. At rest the 42px faces sit in a 58px tray.
        slot_width = size + gap
        zoom = min(gap - 1, max(3, round(size * .14)))
        tile_height = size + zoom
        height = tile_height + 10
        side = max(1, 7 - gap // 2)
        width = 2 * side + slot_width * len(apps)
        self.dock_width = width
        self.dock_height = height
        Layer.set_exclusive_zone(self.dock, height + 8)
        Layer.set_margin(self.dock, Layer.Edge.BOTTOM, 8)

        overlay = Gtk.Overlay()
        overlay.add(tray_art(width, height, self.palette, self.chrome_alpha, self.filtered, self.dark))
        strip = Gtk.Box(margin_start=side, margin_end=side, margin_top=3, margin_bottom=3)
        strip.get_style_context().add_class("dock-strip")
        overlay.add_overlay(strip)
        for app in apps:
            label, _, _ = APPS[app]
            tile = accessible_button(label, lambda key=app: self.activate(key))
            tile.set_size_request(slot_width, tile_height)
            tile.set_sensitive(bool(shutil.which(command_for(app)[0])) or bool(matching(self.windows, app)))
            tile.connect("button-press-event", self.context, app)
            prominent = app == "searchlight"
            if prominent:
                tile.get_style_context().add_class("command-tile")
            normal = min(size + 2, tile_height) if prominent else size
            picture = dock_icon(app, self.dark, normal)
            if self.magnify and not self.quiet:
                enable_magnification(tile, picture, normal, tile_height)
            tile.add(picture)
            column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, valign=Gtk.Align.CENTER)
            column.pack_start(tile, False, False, 0)
            dot = Gtk.Box(halign=Gtk.Align.CENTER)
            dot.set_size_request(3, 3)
            dot.get_style_context().add_class("running-dot")
            column.pack_start(dot, False, False, 0)
            if app in self.pins:
                tile.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [DRAG_TARGET], Gdk.DragAction.MOVE)
                tile.drag_dest_set(Gtk.DestDefaults.ALL, [DRAG_TARGET], Gdk.DragAction.MOVE)
                tile.connect("drag-data-get", self.drag_data, app)
                tile.connect("drag-data-received", self.drag_received, app)
            strip.pack_start(column, False, False, 0)
            self.buttons[app] = tile, dot
        holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        holder.set_size_request(width, -1)
        holder.pack_start(overlay, False, False, 0)
        self.dock_face = overlay
        self.dock.add(holder)
        self.dock.show_all()
        if self.auto_hide:
            self.hide_dock()
        self.update_indicators()

    def hide_dock(self):
        self.hide_timer = None
        if self.auto_hide and self.buttons and not (self.menu and self.menu.get_visible()):
            self.dock_face.hide()
            self.dock.get_child().set_size_request(self.dock_width, 5)
            Layer.set_margin(self.dock, Layer.Edge.BOTTOM, 0)
            Layer.set_exclusive_zone(self.dock, 5)
        return GLib.SOURCE_REMOVE

    def on_dock_enter(self, _window, _event):
        if self.hide_timer:
            GLib.source_remove(self.hide_timer)
            self.hide_timer = None
        if self.auto_hide and self.buttons and not self.dock_face.get_visible():
            self.dock_face.show()
            # Anchor flush to the edge while auto-hide is on so the new pixels
            # never open a gap under the pointer that triggered the reveal.
            Layer.set_exclusive_zone(self.dock, self.dock_height)
        return Gdk.EVENT_PROPAGATE

    def on_dock_leave(self, _window, event):
        if self.auto_hide and event.detail != Gdk.NotifyType.INFERIOR and not self.hide_timer:
            self.hide_timer = GLib.timeout_add(450, self.hide_dock)
        return Gdk.EVENT_PROPAGATE

    def update_indicators(self):
        for app, (button, dot) in self.buttons.items():
            windows = matching(self.windows, app)
            if windows:
                self.launching.discard(app)
            style = dot.get_style_context()
            if windows:
                style.add_class("active")
            else:
                style.remove_class("active")
            label = APPS[app][0]
            if len(windows) > 1:
                label = f"{label}, {len(windows)} windows"
            if app in self.launching:
                label = f"Opening {label}"
            if not button.get_sensitive():
                label = f"{label} unavailable"
            set_button_label(button, label)

    def activate(self, app):
        button = self.buttons[app][0]
        def choose(output):
            windows = matching(parse_windows(output), app) if output is not None else matching(self.windows, app)
            if len(windows) == 1:
                select_window(windows[0])
            elif len(windows) > 1:
                entries = [(display_label(window), lambda selected=window: select_window(selected)) for window in windows]
                self.menu = menu_for(button, entries)
            elif app not in self.launching and start(command_for(app)):
                self.launching.add(app)
                self.update_indicators()

                def complete():
                    self.launching.discard(app)
                    self.update_indicators()
                    return GLib.SOURCE_REMOVE

                GLib.timeout_add_seconds(8, complete)
        query(("wlrctl", "toplevel", "list"), choose, 2)

    def save_pins(self, pins):
        try:
            update_dock(lambda dock: dock.update(pins=pins))
            self.apply_preferences()
        except OSError as error:
            print(f"neinos-desktop: could not save the dock: {error}", file=sys.stderr)

    def move(self, app, index):
        pins = self.pins.copy()
        pins.remove(app)
        pins.insert(index, app)
        if pins != self.pins:
            self.save_pins(pins)

    def context(self, widget, event, app):
        if event.button != 3:
            return Gdk.EVENT_PROPAGATE
        entries = []
        for window in matching(self.windows, app):
            label = display_label(window)
            entries.append((f"Focus {label}", lambda selected=window: select_window(selected)))
            entries.append((f"Minimise {label}", lambda selected=window: select_window(selected, "minimize")))
        if entries:
            entries.append((None, None))
        if app in self.pins:
            index = self.pins.index(app)
            entries.append(("Unpin from dock", lambda: self.save_pins([key for key in self.pins if key != app])))
            if index > 0:
                entries.append(("Move left", lambda: self.move(app, index - 1)))
            if index + 1 < len(self.pins):
                entries.append(("Move right", lambda: self.move(app, index + 1)))
        else:
            entries.append(("Pin to dock", lambda: self.save_pins(self.pins + [app])))
        self.menu = menu_for(widget, entries, event)
        return Gdk.EVENT_STOP

    def drag_data(self, _widget, _context, selection, _info, _timestamp, app):
        selection.set(selection.get_target(), 8, app.encode("ascii"))

    def drag_received(self, _widget, context, _x, _y, selection, _info, timestamp, target):
        source = (selection.get_data() or b"").decode("ascii", errors="replace")
        valid = source in self.pins and target in self.pins
        Gtk.drag_finish(context, valid, False, timestamp)
        if valid and source != target:
            GLib.idle_add(self.move, source, self.pins.index(target))


def standalone_overview():
    window = Gtk.Window(title="Workspaces", default_width=360, default_height=260)
    window.set_position(Gtk.WindowPosition.CENTER)
    window.connect("destroy", Gtk.main_quit)
    scroller = Gtk.ScrolledWindow()
    content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=18)
    window.add(scroller)
    scroller.add(content)

    def append(label, action):
        button = Gtk.Button(label=label)
        button.set_size_request(-1, 40)
        button.connect("clicked", lambda _: (action(), window.destroy()))
        content.pack_start(button, False, False, 0)
        button.show()

    for label, command in workspace_options():
        append(label, command)

    def add_windows(result):
        for client in parse_windows(result):
            append(display_label(client), lambda selected=client: select_window(selected))

    query(("wlrctl", "toplevel", "list"), add_windows)
    window.show_all()
    Gtk.main()


def main():
    if sys.argv[1:] == ["overview"]:
        standalone_overview()
        return 0
    if not Layer.is_supported():
        print("neinos-desktop: the compositor does not support native layer surfaces", file=sys.stderr)
        return 1
    desktop = Desktop()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
