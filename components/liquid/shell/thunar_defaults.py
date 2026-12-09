"""Initialize native Thunar chrome and geometry when the user has no saved preference."""
import json
import os
from pathlib import Path
import shutil
import subprocess


def initial_size(outputs):
    for output in outputs:
        if not output.get("enabled"):
            continue
        mode = next((mode for mode in output["modes"] if mode.get("current")), None)
        if not mode:
            continue
        scale = max(.5, float(output["scale"]))
        w, h = mode["width"] / scale, mode["height"] / scale
        if output.get("transform") in ("90", "270", "flipped-90", "flipped-270"):
            w, h = h, w
        return (round(min(max(400, w * .61), w * .92)), round(min(max(290, h * .61), h * .74)))
    return None


def initialize():
    if not shutil.which("xfconf-query"):
        return
    query = ["xfconf-query", "-c", "thunar"]
    def run(args):
        return subprocess.run(args, capture_output=True, timeout=1.5, check=False, text=True)
    try:
        # A previous Thunar launch can have saved only one axis or a maximized state.
        existing = run(query + ["-l"])
        keys = set(existing.stdout.splitlines())
        defaults = {
            "/misc-use-csd": ("bool", "true"),
            "/last-menubar-visible": ("bool", "false"),
            "/last-location-bar": ("string", "ThunarLocationButtons"),
            "/misc-image-preview-mode": ("string", "THUNAR_IMAGE_PREVIEW_MODE_STANDALONE"),
        }
        if not keys.intersection({"/last-window-width", "/last-window-height", "/last-window-maximized"}) and shutil.which("wlr-randr"):
            outputs = run(["wlr-randr", "--json"])
            if not outputs.returncode:
                dimensions = initial_size(json.loads(outputs.stdout))
                if dimensions:
                    for axis, value in zip(("width", "height"), dimensions):
                        defaults["/last-window-" + axis] = ("int", str(value))
        for key, (kind, value) in defaults.items():
            if key not in keys:
                run(query + ["-p", key, "--create", "-t", kind, "-s", value])
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired):
        pass


if __name__ == "__main__":
    initialize()
    os.execvp("thunar", ["thunar", str(Path.home())])
