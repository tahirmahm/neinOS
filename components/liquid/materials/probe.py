#!/usr/bin/env python3
"""Report the material features that the installed neinOS clients can use."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import wayfire_profile


_PROFILES = ("Auto", "Liquid", "Frost", "Translucent", "Solid")
_BLUR_GLOBALS = {"ext_background_effect_manager_v1", "org_kde_kwin_blur_manager"}
_GLOBAL_LINE = re.compile(r"^[ \t]*interface: '([a-z0-9_]+)',[ \t]+version: ", re.MULTILINE)


def requested_profile(environ):
    base = Path(environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        with (base / "neinos-shell" / "settings.json").open("rb") as settings:
            data = settings.read(65537)
        if len(data) <= 65536:
            values = json.loads(data)
            if isinstance(values, dict) and values.get("appearance") in _PROFILES:
                return values["appearance"]
    except (OSError, UnicodeError, ValueError):
        pass
    return "Auto"


def blur_protocols(environ):
    if not environ.get("WAYLAND_DISPLAY"):
        return []
    executable = shutil.which("wayland-info", path=environ.get("PATH", os.defpath))
    if executable is None:
        return []
    try:
        result = subprocess.run(
            [executable], env=dict(environ, LC_ALL="C"),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, errors="replace", check=True, timeout=1.5,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return sorted(set(_GLOBAL_LINE.findall(result.stdout)) & _BLUR_GLOBALS)


def report(environ=None):
    environ = os.environ if environ is None else environ
    requested = requested_profile(environ)
    advertised = blur_protocols(environ)
    session = "unknown"
    if environ.get("WAYLAND_DISPLAY"):
        session = "wayland"
    elif environ.get("DISPLAY"):
        session = "x11"
    compositor = environ.get("NEINOS_COMPOSITOR", "").lower()
    if compositor not in {"labwc", "swayfx", "wayfire", "kwin"}:
        compositor = "unknown"
    renderer = environ.get("WLR_RENDERER", "").lower()
    if renderer not in {"pixman", "gles2", "vulkan"}:
        renderer = "unknown"
    frost_reason = (
        "This desktop has no client adapter for its advertised backdrop blur."
        if advertised else "Compositor backdrop blur is unavailable on this desktop."
    )
    opt = {}
    if session == "wayland" and compositor == "wayfire":
        opt = wayfire_profile.snapshot(environ.get("WAYFIRE_SOCKET"))
    alpha = session == "wayland" and (compositor == "labwc" or opt.get("authenticated", False))
    active = opt.get("active") or (
        "Translucent" if alpha and requested != "Solid" else "Solid")
    if opt.get("frost"):
        frost_reason = "Compositor blur is available on the calibrated native shell surfaces."
    return {
        "schema": 1,
        "session": session,
        "compositor": compositor,
        "renderer": renderer,
        "requested": requested,
        "selected": active,
        "active": active,
        "profiles": {
            "Auto": {"available": True, "reason": f"{active} is active on this desktop."},
            "Liquid": {"available": bool(opt.get("liquid")), "reason":
                       "Calibrated compositor edge displacement on native shell surfaces."
                       if opt.get("liquid") else "Compositor refraction is unavailable on this desktop."},
            "Frost": {"available": bool(opt.get("frost")), "reason": frost_reason},
            "Translucent": {
                "available": alpha,
                "reason": "Composited alpha on native shell surfaces." if alpha else
                          "Requires a supported native Wayland session.",
            },
            "Solid": {"available": True, "reason": "Opaque surfaces with consistent contrast."},
        },
        "blur_protocols": advertised,
    }


if __name__ == "__main__":
    print(json.dumps(report()))
