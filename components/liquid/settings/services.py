"""Bounded local service adapters for the native Settings surfaces."""

import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4


SCALES = (1, 1.25, 1.5, 1.75, 2)
SINK = "@DEFAULT_AUDIO_SINK@"
TIMEOUT = 4
PREVIEW_SECONDS = 15


class ServiceError(RuntimeError):
    """An understandable failure from an explicit local setting change."""


def command(*args, timeout=TIMEOUT):
    environment = dict(os.environ, LC_ALL="C")
    try:
        operation = subprocess.run(args, env=environment, text=True, capture_output=True,
                                   timeout=timeout, check=True)
    except (OSError, UnicodeError, subprocess.SubprocessError) as error:
        raise ServiceError(f"{args[0]} could not complete this request.") from error
    return operation.stdout


@contextlib.contextmanager
def locked(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected a preferences object in {path.name}.")
    return data


def write_json(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


class Preferences:
    def __init__(self):
        self.directory = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "neinos-shell"
        self.path = self.directory / "settings.json"

    def read(self):
        return read_json(self.path)

    def update(self, mutate):
        with locked(self.directory / "settings.lock"):
            try:
                current = self.read()
                mutate(current)
                write_json(self.path, current)
            except (OSError, ValueError) as error:
                raise ServiceError("Settings could not be saved. Check access to your settings file.") from error
            return current


CONTROL_MODULES = ("connections", "brightness", "sound", "actions")


def control_layout(prefs):
    saved = prefs.get("controlCentre", {})
    saved = saved if isinstance(saved, dict) else {}
    order = saved.get("order")
    order = [item for item in order if isinstance(item, str) and item in CONTROL_MODULES] if isinstance(order, list) else []
    hidden = saved.get("hidden")
    return {"order": list(dict.fromkeys(order + list(CONTROL_MODULES))),
            "hidden": [item for item in CONTROL_MODULES if isinstance(hidden, list) and item in hidden],
            "pinned": saved.get("pinned") is True, "wide": saved.get("wide") is True}


def fallback_materials():
    reason = "The available compositor path uses opaque surfaces."
    return {
        "selected": "Solid",
        "profiles": {
            "Auto": {"available": True, "reason": "Choose the best supported profile."},
            "Solid": {"available": True, "reason": "Opaque surfaces with stable contrast."},
            "Frost": {"available": False, "reason": reason},
            "Liquid": {"available": False, "reason": reason},
        },
    }


def materials():
    try:
        try:
            raw = command("neinos-materials")
        except ServiceError as error:
            if not isinstance(error.__cause__, subprocess.TimeoutExpired):
                raise
            # The first read may overlap cold compositor or Qt initialization.
            raw = command("neinos-materials", timeout=15)
        result = json.loads(raw)
        profiles = result["profiles"]
        if (result.get("selected") in ("Solid", "Translucent", "Frost", "Liquid") and
                all(type(profiles[name]["available"]) is bool and
                    isinstance(profiles[name]["reason"], str)
                    for name in ("Auto", "Solid", "Frost", "Liquid"))):
            return result
    except (KeyError, TypeError, ValueError, ServiceError):
        pass
    return fallback_materials()


def display_outputs():
    # A busy compositor can delay the read during a window resize. A failed
    # read must not look like a disconnected display to the UI or watchdog.
    for attempt in range(2):
        try:
            outputs = json.loads(command("wlr-randr", "--json"))
            if not isinstance(outputs, list):
                raise ValueError("Invalid output configuration")
            break
        except (ServiceError, ValueError) as error:
            if attempt:
                raise ServiceError("The compositor did not return its display configuration. Try again.") from error
            time.sleep(.15)
    result = []
    enabled = [entry for entry in outputs if isinstance(entry, dict) and entry.get("enabled") and entry.get("name")]
    for entry in enabled:
        mode = next((mode for mode in entry.get("modes", []) if mode.get("current")), None)
        if mode is None:
            continue
        width, height = mode["width"], mode["height"]
        if entry.get("transform") in ("90", "270", "flipped-90", "flipped-270"):
            width, height = height, width
        supported = [scale for scale in SCALES if width / scale >= 600 and height / scale >= 450]
        current = float(entry.get("scale", 1))
        if current not in supported:
            supported = sorted([*supported, current])
        name = entry["name"]
        description = entry.get("description") or name
        if name.lower().startswith(("virtual-", "headless-")) or "qemu" in description.lower():
            suffix = f" · {name}" if len(enabled) > 1 else ""
            description = "Virtual display" + suffix
        result.append({"name": name, "label": description,
                       "scale": current, "options": [{"value": val, "label": f"{val:.0%}"}
                                                     for val in supported]})
    return result


def set_scale(output, scale):
    command("wlr-randr", "--output", output, "--scale", f"{scale:g}")


class DisplayPreview:
    def __init__(self, preferences):
        self.preferences = preferences
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        self.directory = Path(runtime) / "neinos-shell" if runtime else None

    def _paths(self):
        if self.directory is None:
            raise ServiceError("A Wayland session is required to preview a display change.")
        return self.directory / "display-preview.lock", self.directory / "display-preview.json"

    def start(self, output, target, watchdog_entry):
        lock, receipt = self._paths()
        with locked(lock):
            previous = read_json(receipt)
            if previous:
                if previous.get("expires", 0) > time.monotonic():
                    raise ServiceError("A display change is already awaiting confirmation.")
                self._restore(previous)
                receipt.unlink(missing_ok=True)
            display = next((item for item in display_outputs() if item["name"] == output), None)
            if display is None or target not in [option["value"] for option in display["options"]]:
                raise ServiceError("This display scale is unavailable.")
            if target == display["scale"]:
                return {}
            state = {"token": uuid4().hex, "output": output, "old": display["scale"],
                     "target": target, "expires": time.monotonic() + PREVIEW_SECONDS}
            write_json(receipt, state)
            try:
                # The recovery process outlives this window, including a forced quit.
                subprocess.Popen([*watchdog_entry, state["token"]], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
            except OSError as error:
                receipt.unlink()
                raise ServiceError("Display recovery could not be started.") from error
            try:
                set_scale(output, target)
            except ServiceError:
                # Leave the receipt armed: the compositor may have applied the request
                # before its response timed out.
                raise ServiceError("The display did not confirm the requested scale.") from None
            state["expires"] = time.monotonic() + PREVIEW_SECONDS
            write_json(receipt, state)
            return state

    def _restore(self, state):
        # A genuine disconnect or a third-party scale change ends this preview.
        display = next((item for item in display_outputs() if item["name"] == state["output"]), None)
        if display is not None and display["scale"] == state["target"]:
            set_scale(state["output"], state["old"])

    def finish(self, token, keep):
        lock, receipt = self._paths()
        with locked(lock):
            state = read_json(receipt)
            if state.get("token") != token:
                return False
            if keep and time.monotonic() < state["expires"]:
                def persist(current):
                    outputs = current.setdefault("outputs", {})
                    if not isinstance(outputs, dict):
                        raise ValueError("Invalid display preferences")
                    outputs[state["output"]] = f"{state['target']:g}"

                self.preferences.update(persist)
                receipt.unlink()
                return True
            self._restore(state)
            receipt.unlink(missing_ok=True)
            return False

    def watchdog(self, token):
        lock, receipt = self._paths()
        with locked(lock):
            state = read_json(receipt)
            if state.get("token") != token:
                return
            delay = state["expires"] - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        for attempt in range(3):
            try:
                self.finish(token, keep=False)
                return
            except ServiceError:
                if attempt < 2:
                    time.sleep(1)
        # Keep the receipt so the next attempt can recover the previous scale.


def sound():
    unavailable = {"available": False, "outputs": [], "reason": "No audio output is available."}
    try:
        volume = command("wpctl", "get-volume", SINK)
        details = command("wpctl", "inspect", SINK)
        if 'node.name = "auto_null"' in details or 'node.description = "Dummy Output"' in details:
            return unavailable
        measurement = re.search(r"Volume:\s+([0-9.]+)", volume)
        if not measurement:
            return unavailable
        name = re.search(r'node.description\s*=\s*"([^"\n]+)"', details)
        try:
            outputs = parse_sinks(command("wpctl", "status"))
        except ServiceError:
            outputs = []
        return {"available": True, "value": min(100, round(float(measurement[1]) * 100)),
                "muted": "[MUTED]" in volume, "name": name[1] if name else "Default output",
                "outputs": outputs}
    except (ServiceError, ValueError):
        return unavailable


def parse_sinks(status):
    inside = False
    rows = []
    for line in status.splitlines():
        if re.search(r"\bSinks:\s*$", line):
            inside = True
            continue
        if inside and re.search(r"\b(?:Sources|Filters|Streams|Devices):\s*$", line):
            break
        if inside:
            match = re.search(r"([* ]|^)(\d+)\.\s+(.+?)(?:\s+\[vol:[^\]]+\])?\s*$", line)
            if match and match[3] != "Dummy Output":
                rows.append({"id": match[2], "name": match[3], "active": "*" in line[:match.start(2)]})
    return rows


def network():
    unavailable = {"available": False, "reason": "Network controls are unavailable in this session."}
    try:
        summary = command("nmcli", "-t", "-f", "STATE,CONNECTIVITY,WIFI", "general", "status").strip().split(":")
        if len(summary) != 3:
            return unavailable
        devices = command("nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device", "status").splitlines()
    except ServiceError:
        return unavailable
    active = next((line.split(":", 2)[2] for line in devices if re.match(r"(?:ethernet|wifi):connected:", line)), "")
    wifi_name = next((line.split(":", 2)[2] for line in devices if line.startswith("wifi:connected:")), "")
    state = {"connected": "Connected", "connected (local only)": "Connected locally",
             "connected (site only)": "Connected to local network", "connecting": "Connecting",
             "disconnecting": "Disconnecting", "asleep": "Networking off"}.get(summary[0], "Disconnected")
    return {"available": True, "stateLabel": state, "scope": summary[1],
            "name": active.replace(r"\:", ":").replace(r"\\", "\\"),
            "wifiName": wifi_name.replace(r"\:", ":").replace(r"\\", "\\"),
            "wifiAvailable": any(line.startswith("wifi:") and ":unmanaged:" not in line for line in devices),
            "wifiEnabled": summary[2] == "enabled"}


def bluetooth():
    if shutil.which("bluetoothctl"):
        try:
            details = command("bluetoothctl", "show")
            power = re.search(r"^\s*Powered: (yes|no)\s*$", details, re.MULTILINE)
            if power:
                return {"available": True, "enabled": power[1] == "yes"}
        except ServiceError:
            pass
    return {"available": False}


def backlight(root=Path("/sys/class/backlight")):
    # VirtIO displays generally do not expose physical panel brightness.
    for device in sorted(root.glob("*")):
        try:
            maximum = int((device / "max_brightness").read_text())
            current = int((device / "brightness").read_text())
            if maximum > 0 and 0 <= current <= maximum and shutil.which("busctl"):
                return {"available": True, "device": device.name, "max": maximum,
                        "value": round(100 * current / maximum)}
        except (OSError, ValueError):
            continue
    return {"available": False}


def notifications():
    roots = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    for location in roots:
        path = Path(location) / "neinos-shell" / "mako.ini"
        try:
            contents = path.read_text(encoding="utf-8")
            if re.search(r"(?m)^\[mode=do-not-disturb\]\s*\ninvisible=1\s*$", contents):
                modes = command("makoctl", "mode").split()
                return {"available": True, "quiet": "do-not-disturb" in modes}
        except (OSError, ServiceError):
            continue
    return {"available": False}


def can_power_off():
    try:
        return command("busctl", "--system", "call", "org.freedesktop.login1", "/org/freedesktop/login1",
                       "org.freedesktop.login1.Manager", "CanPowerOff").strip() == 's "yes"'
    except ServiceError:
        return False


def application_links():
    return {"searchlight": bool(shutil.which("neinos-searchlight")),
            "models": bool(shutil.which("neinos-intelligence")),
            "plugins": bool(shutil.which("neinos-plugins")),
            "networkEditor": bool(shutil.which("nm-connection-editor"))}


def product_version():
    for location in (Path("/etc/neinos-release"), Path("/usr/lib/neinos-release")):
        if location.is_file():
            return location.read_text(encoding="utf-8").strip()
    return "0.3 development"
