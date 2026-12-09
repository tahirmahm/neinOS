"""Remember a supported mode for the QEMU monitor with a tiny preferred EDID."""
import json
import os
from pathlib import Path
import re
import tempfile


def state_file(output):
    name = output.get("name", "")
    if not (output.get("enabled") and re.fullmatch(r"Virtual-[0-9]{1,3}", name)
            and output.get("model") == "QEMU Monitor"):
        return None
    state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state")
    return state / "neinos-shell" / f"qemu-{name}.json"


def current_mode(output):
    return next((mode for mode in output.get("modes", []) if mode.get("current")), None)


def mode_tuple(mode):
    return mode["width"], mode["height"], round(float(mode["refresh"]), 3)


def preferred_mode(output):
    state = state_file(output)
    current = current_mode(output)
    if not state or not current or not current.get("preferred"):
        return None
    if current["width"] >= 960 and current["height"] >= 600:
        return None
    try:
        saved = tuple(json.loads(state.read_text(encoding="utf-8")))
    except FileNotFoundError:
        saved = None
    except (OSError, ValueError, TypeError):
        return None
    if saved is not None:
        return next((mode for mode in output["modes"] if mode_tuple(mode) == saved), None)
    for size in ((1440, 900), (1280, 800)):
        matching = [mode for mode in output["modes"] if (mode["width"], mode["height"]) == size]
        if matching:
            return min(matching, key=lambda mode: abs(float(mode["refresh"]) - 60))
    return None


def remember(output):
    state = state_file(output)
    mode = current_mode(output)
    if not state or not mode:
        return
    contents = json.dumps(mode_tuple(mode)) + "\n"
    try:
        if state.is_file() and state.read_text(encoding="utf-8") == contents:
            return
        state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", dir=state.parent, delete=False) as out:
            temporary = Path(out.name)
            try:
                out.write(contents)
                out.close()
                temporary.replace(state)
            finally:
                temporary.unlink(missing_ok=True)
    except OSError:
        pass
