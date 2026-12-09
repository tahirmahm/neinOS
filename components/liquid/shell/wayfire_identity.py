"""Verify the bundled optional Wayfire library before making it available to the loader."""
import hashlib
import json
from pathlib import Path
import stat

MANIFEST = Path("/usr/share/neinos-kern/wayfire-materials.json")
PLUGIN = Path("/usr/lib/aarch64-linux-gnu/wayfire/libblur.so")
PRIVATE = Path("/usr/lib/neinos/wayfire/refraction/libwayfire-blur-base.so")


def trusted_file(path):
    mode = path.stat()
    return stat.S_ISREG(mode.st_mode) and mode.st_uid == 0 and not mode.st_mode & 0o022


def verified_refraction():
    try:
        if not all(trusted_file(path) for path in (MANIFEST, PLUGIN, PRIVATE)):
            return False
        expected = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for path, key in ((PLUGIN, "stock_plugin_sha256"), (PRIVATE, "private_base_sha256")):
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected.get(key):
                    return False
        return True
    except (OSError, ValueError, AttributeError):
        return False


def mapped_refraction(pid):
    try:
        expected = PRIVATE.stat()
        for line in Path(f"/proc/{pid}/maps").read_text().splitlines():
            fields = line.split(maxsplit=5)
            if len(fields) == 6 and fields[5] == str(PRIVATE) and int(fields[4]) == expected.st_ino:
                return True
    except (OSError, ValueError):
        pass
    return False
