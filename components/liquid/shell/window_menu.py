#!/usr/bin/env python3
"""Native context menu for a specific Wayfire server-decorated window."""
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gtk, GtkLayerShell
from wayfire_ipc import request


def show(view_id):
    view = next(v for v in request("window-rules/list-views", {}) if v["id"] == view_id)
    if not view["mapped"]:
        return
    output = next(o for o in request("window-rules/list-outputs", {}) if o["id"] == view["output-id"])
    display = Gdk.Display.get_default()
    origin = output["geometry"]
    monitor = display.get_monitor_at_point(origin["x"] + origin["width"] // 2, origin["y"] + origin["height"] // 2)
    window = Gtk.Window()
    window.set_title("Window actions")
    window.set_app_paintable(True)
    window.set_visual(window.get_screen().get_rgba_visual())
    GtkLayerShell.init_for_window(window)
    GtkLayerShell.set_namespace(window, "neinos-window-actions")
    GtkLayerShell.set_monitor(window, monitor)
    GtkLayerShell.set_layer(window, GtkLayerShell.Layer.OVERLAY)
    GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.EXCLUSIVE)
    for edge in (GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT, GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM):
        GtkLayerShell.set_anchor(window, edge, True)
    GtkLayerShell.set_exclusive_zone(window, -1)

    css = Gtk.CssProvider()
    css.load_from_data(b"""
        window {background-color: transparent;}
        #window-actions {background: #f9f9fa; color: #141416; border: 1px solid #aaaab0;
                         border-radius: 9px; padding: 4px; box-shadow: 0 3px 8px alpha(black, .20);}
        #window-actions button {color: #141416; background: transparent; border: none;
                                border-radius: 5px; padding: 4px 9px; min-height: 18px; font-size: 13px;}
        #window-actions button:hover, #window-actions button:focus {background: #ffda36;}
    """)
    Gtk.StyleContext.add_provider_for_screen(window.get_screen(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    outside = Gtk.EventBox()
    outside.set_visible_window(False)
    outside.connect("button-press-event", lambda *_: (Gtk.main_quit(), True)[1])
    fixed = Gtk.Fixed()
    outside.add(fixed)
    menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    menu.set_name("window-actions")
    g = view["geometry"]

    def activate(_button, method):
        try:
            request(method, {"view_id": view_id})
        finally:
            Gtk.main_quit()

    for label, method in (("Maximize", "grid/slot_c"), ("Restore", "grid/restore"),
                          ("Tile left", "grid/slot_l"), ("Tile right", "grid/slot_r")):
        button = Gtk.Button(label=label)
        button.get_child().set_xalign(0)
        button.connect("clicked", activate, method)
        menu.pack_start(button, False, False, 0)
    menu.show_all()
    preferred = menu.get_preferred_size()[1]
    fixed.put(menu, max(0, min(g["x"] + 40, origin["width"] - preferred.width - 6)),
              max(0, min(g["y"] + 28, origin["height"] - preferred.height - 6)))
    window.add(outside)
    def key(_window, event):
        if event.keyval == Gdk.KEY_Escape:
            Gtk.main_quit()
            return True
        return False
    window.connect("key-press-event", key)
    window.connect("destroy", lambda *_: Gtk.main_quit())
    window.show_all()
    Gtk.main()


if __name__ == "__main__":
    try:
        show(int(sys.argv[1]))
    except (IndexError, ValueError, OSError, EOFError, KeyError, StopIteration) as error:
        sys.exit(f"Window menu unavailable: {error}")
