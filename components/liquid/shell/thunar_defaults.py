"""Initialize native Thunar chrome and geometry when the user has no saved preference."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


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


CSD_KEY = "/misc-use-csd"


def decoration_preference(restore=False):
    """Save the pre-update value before selecting GTK server decoration."""
    state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "neinos-shell"
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = state / "thunar-csd-before-phase-a"
    def query(*args):
        return subprocess.run(["xfconf-query", "-c", "thunar", *args], check=True,
                              capture_output=True, timeout=6, text=True).stdout.strip()

    with (state / "thunar-decoration.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if restore and not backup.exists():
            return
        keys = set(query("-l").splitlines())
        value = query("-p", CSD_KEY) if CSD_KEY in keys else "unset"
        if value not in {"unset", "true", "false"}:
            raise ValueError(f"Unexpected Thunar decoration value: {value}")
        if restore:
            old = backup.read_text().strip()
            if old not in {"unset", "true", "false"}:
                raise ValueError("Invalid saved Thunar decoration preference")
            if value == "false" and old != value:
                if old == "unset":
                    query("-p", CSD_KEY, "--reset")
                else:
                    query("-p", CSD_KEY, "-s", old)
            backup.unlink()
            return
        if backup.exists():
            return
        with tempfile.NamedTemporaryFile(mode="w", dir=state, delete=False) as tmp:
            tmp.write(value + "\n")
        Path(tmp.name).replace(backup)
        if value != "false":
            args = ["--create", "-t", "bool"] if value == "unset" else []
            try:
                query("-p", CSD_KEY, *args, "-s", "false")
            except (OSError, subprocess.SubprocessError):
                # Preserve the backup if a timed-out client actually wrote false.
                if CSD_KEY not in query("-l").splitlines() or query("-p", CSD_KEY) != "false":
                    backup.unlink()
                raise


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
            "/last-menubar-visible": ("bool", "false"),
            "/last-location-bar": ("string", "ThunarLocationButtons"),
            "/misc-image-preview-mode": ("string", "THUNAR_IMAGE_PREVIEW_MODE_STANDALONE"),
        }
        if os.getenv("NEINOS_SERVER_CONTROLS") != "1":
            defaults[CSD_KEY] = ("bool", "true")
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
    restoring = sys.argv[1:] == ["--restore-decoration"]
    preparing = sys.argv[1:] == ["--prepare-decoration"]
    if restoring or os.getenv("NEINOS_SERVER_CONTROLS") == "1":
        try:
            decoration_preference(restore=restoring)
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            print(f"Thunar decoration preference unavailable: {error}", file=sys.stderr)
            if restoring or preparing:
                sys.exit(1)
    if restoring or preparing:
        sys.exit(0)
    initialize()
    os.execvp("thunar", ["thunar", str(Path.home())])
