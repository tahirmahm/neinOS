#!/usr/bin/env python3
"""Read the current guest's Qt and compositor scale after a native Settings action."""

import json
from pathlib import Path
import subprocess
import sys
import time

from PySide6.QtGui import QGuiApplication


def main():
    phase = sys.argv[1]
    app = QGuiApplication([])
    screen = app.primaryScreen()
    started = time.monotonic()
    process = subprocess.run(["wlr-randr", "--json"], capture_output=True, text=True, timeout=30)
    elapsed = time.monotonic() - started
    outputs = []
    for output in json.loads(process.stdout) if process.returncode == 0 else []:
        mode = next((mode for mode in output["modes"] if mode.get("current")), {})
        outputs.append({"name": output["name"], "enabled": output["enabled"],
                        "scale": output["scale"], "physical_mode": mode,
                        "transform": output.get("transform")})
    prefs = Path.home() / ".config/neinos-shell/settings.json"
    values = {"phase": phase, "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
              "qt_geometry": screen.geometry().getRect(), "qt_available": screen.availableGeometry().getRect(),
              "qt_device_pixel_ratio": screen.devicePixelRatio(), "qt_platform": app.platformName(),
              "compositor_outputs": outputs, "wlr_query_seconds": round(elapsed, 3),
              "wlr_query_status": process.returncode, "wlr_error": process.stderr,
              "preferences": json.loads(prefs.read_text()) if prefs.exists() else {}}
    print(json.dumps(values), flush=True)


if __name__ == "__main__":
    main()
