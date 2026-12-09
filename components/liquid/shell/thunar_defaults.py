"""Supply initial file-window dimensions through Thunar's native preferences."""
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
    if not shutil.which("xfconf-query") or not shutil.which("wlr-randr"):
        return
    query = ["xfconf-query", "-c", "thunar"]
    def run(args):
        return subprocess.run(args, capture_output=True, timeout=1.5, check=False, text=True)
    try:
        # A previous Thunar launch can have saved only one axis or a maximized state.
        existing = run(query + ["-l"])
        keys = set(existing.stdout.splitlines())
        if keys.intersection({"/last-window-width", "/last-window-height", "/last-window-maximized"}):
            return
        outputs = run(["wlr-randr", "--json"])
        if outputs.returncode:
            return
        dimensions = initial_size(json.loads(outputs.stdout))
        if dimensions:
            for axis, value in zip(("width", "height"), dimensions):
                run(query + ["-p", "/last-window-" + axis, "--create", "-t", "int", "-s", str(value)])
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired):
        pass


if __name__ == "__main__":
    initialize()
    os.execvp("thunar", ["thunar", str(Path.home())])
