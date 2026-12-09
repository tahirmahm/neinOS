"""Recognize the packaged, calibrated Wayfire compositor path."""

import hashlib
import json
from pathlib import Path
import re
import sys

PLUGIN = Path("/usr/lib/aarch64-linux-gnu/wayfire/libblur.so")
STOCK = Path("/usr/lib/aarch64-linux-gnu/libwayfire-blur-base.so")
PRIVATE = Path("/usr/lib/neinos/wayfire/refraction/libwayfire-blur-base.so")
MANIFEST = Path("/usr/share/neinos-kern/wayfire-materials.json")
SCOPE = frozenset({"neinos-panel", "neinos-dock", "org.neinos.Searchlight", "org.neinos.ControlCentre"})


def scoped_matcher(expression):
    clauses = [re.fullmatch(r'\s*app_id\s+is\s+"([^"]+)"\s*', part)
               for part in expression.split("|")]
    return all(clauses) and {match[1] for match in clauses} == SCOPE


def verified_file(path, digest):
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        return False
    try:
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == digest
    except OSError:
        return False


def classify(meta, plugins, matcher, method, switch, mapped):
    if meta.get("schema") != 1 or meta.get("debian_wayfire") != "0.9.0-5" or method != "kawase":
        return {}
    if not scoped_matcher(matcher) or not verified_file(PLUGIN, meta.get("stock_plugin_sha256")):
        return {}
    stock = verified_file(STOCK, meta.get("stock_base_sha256"))
    private = verified_file(PRIVATE, meta.get("private_base_sha256")) and switch in {"true", "false"}
    # A user can select Frost after switching off the plugin. Only active modes
    # require the calibrated libraries to be mapped by this compositor process.
    active = None
    if "blur" in plugins.split() and str(PLUGIN) in mapped:
        if private and str(PRIVATE) in mapped:
            active = "Liquid" if switch == "true" else "Frost"
        elif stock and str(STOCK) in mapped:
            active = "Frost"
    return {"frost": stock or private, "liquid": private, "active": active}


def snapshot(address):
    if not address:
        return {}
    local = Path(__file__).resolve().parent.parent / "shell"
    directory = local if local.is_dir() else Path("/usr/share/neinos-shell")
    sys.path.insert(0, str(directory))
    try:
        from wayfire_identity import trusted_file
        from wayfire_ipc import connection, exchange, peer_pid
        if not trusted_file(MANIFEST):
            return {}
        meta = json.loads(MANIFEST.read_bytes())
        with connection(socket_path=address) as (channel, reader):
            pid = peer_pid(channel)

            def option(name):
                return exchange(channel, reader, "wayfire/get-config-option", {"option": name})["value"]
            plugins = option("core/plugins")
            method = option("blur/method")
            matcher = option("blur/blur_by_default")
            try:
                switch = option("neinos-optics/refraction")
            except ValueError:
                switch = None
            mapped = set()
            with (Path("/proc") / str(pid) / "maps").open() as maps:
                for line in maps:
                    fields = line.rstrip().split(maxsplit=5)
                    if len(fields) != 6 or "x" not in fields[1] or fields[5] not in {str(PLUGIN), str(STOCK), str(PRIVATE)}:
                        continue
                    target = Path(fields[5])
                    if trusted_file(target) and int(fields[4]) == target.stat().st_ino:
                        mapped.add(fields[5])
            state = classify(meta, plugins, matcher, method, switch, mapped)
            state["authenticated"] = True
            return state
    except (OSError, EOFError, ValueError, ImportError, KeyError, TypeError):
        return {}
    finally:
        sys.path.remove(str(directory))
