"""Independent alpha-only panel to measure compositor effects on real GTK surfaces."""
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, GtkLayerShell as Layer

window = Gtk.Window()
window.set_visual(window.get_screen().get_rgba_visual())
Layer.init_for_window(window)
Layer.set_layer(window, Layer.Layer.TOP)
Layer.set_namespace(window, "neinos-panel")
window.set_size_request(440, 190)
window.set_name("optics")
style = Gtk.CssProvider()
alpha = 1.0 if "--solid" in sys.argv else 0.28
style.load_from_data((f"window#optics {{ background: rgba(235,235,235,{alpha}); "
                      "border: 1px solid rgba(255,255,255,.82); border-radius: 24px; box-shadow: none; }").encode())
Gtk.StyleContext.add_provider_for_screen(window.get_screen(), style, 800)
window.show_all()
Gtk.main()
