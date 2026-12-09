#!/usr/bin/python3
"""Read the current graphical session without changing display settings."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=8)
        return p.stdout.strip() if p.returncode == 0 else {"error": p.stderr.strip(), "status": p.returncode}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"error": str(exc)}

def sample():
    pids = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            line = stat.read_text()
            name, fields = line[line.index("(")+1:].rsplit(")", 1)
            if name in {"wayfire","labwc","Xwayland","llama-server"}:
                f = fields.split()
                pids[stat.parent.name] = (name, int(f[11])+int(f[12]), int(f[21])*os.sysconf("SC_PAGE_SIZE")//1024)
        except (OSError, ValueError, IndexError):
            continue
    return pids

qt = "from PySide6.QtGui import QGuiApplication as A;a=A([]);print([(s.name(),s.size().width(),s.size().height(),s.devicePixelRatio()) for s in a.screens()])"
gtk = "import gi;gi.require_version('Gtk','3.0');from gi.repository import Gdk;d=Gdk.Display.get_default();print([(r.width,r.height,m.get_scale_factor()) for m in [d.get_monitor(i) for i in range(d.get_n_monitors())] for r in [m.get_geometry()]])"
before = sample()
start = time.monotonic()
time.sleep(1)
after = sample()
elapsed = time.monotonic()-start
print(json.dumps({
    "outputs": command(["wlr-randr","--json"]),
    "qt_logical_and_dpr": command([sys.executable,"-c",qt]),
    "gtk_logical_and_integer_scale": command([sys.executable,"-c",gtk]),
    "scaling_environment": {k:os.getenv(k) for k in ("QT_SCALE_FACTOR","QT_SCREEN_SCALE_FACTORS","GDK_SCALE","GDK_DPI_SCALE","WLR_RENDERER","LIBGL_ALWAYS_SOFTWARE","XDG_SESSION_TYPE")},
    "render_nodes": [p.name for p in Path("/dev/dri").glob("renderD*")],
    "egl_render_node": command([sys.executable,str(Path(__file__).with_name("renderer.py"))]),
    "cpu_one_core_percent_and_rss_kib": [[name,round(100*(ticks-before[pid][1])/os.sysconf("SC_CLK_TCK")/elapsed,1),rss] for pid,(name,ticks,rss) in after.items() if pid in before],
    "memory": [s for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith(("MemAvailable:", "SwapFree:"))],
    "failed_user_services": command(["systemctl","--user","--failed","--no-legend","--plain"])},indent=2))
