"""Independent, opaque GTK toplevel for compositor measurements."""
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk

GLib.set_prgname("org.neinos.OpticsBackdrop")
window = Gtk.Window(title="Backdrop calibration")
window.set_decorated(False)
# Diagonal high-contrast boundaries reveal displacement normal to every side.
svg = b'''<svg xmlns="http://www.w3.org/2000/svg" width="760" height="420">
<defs><pattern id="stripes" width="80" height="80" patternUnits="userSpaceOnUse"
patternTransform="skewX(-35)"><rect width="80" height="80" fill="#101010"/>
<rect width="40" height="80" fill="white"/></pattern></defs>
<rect width="760" height="420" fill="url(#stripes)"/></svg>'''
loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
loader.write(svg)
loader.close()
window.add(Gtk.Image.new_from_pixbuf(loader.get_pixbuf()))
window.show_all()
Gtk.main()
