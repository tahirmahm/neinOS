#!/usr/bin/env python3
"""Read back the immutable KERN files after installation in the ARM64 builder guest."""
import hashlib
import json
from pathlib import Path
import platform
import stat


def verify(path, expected):
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise ValueError(f"{path} must be a root-owned regular file with safe permissions")
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"installed SHA-256 mismatch for {path}")
    return {"bytes": info.st_size, "sha256": actual}


def inspect():
    if platform.machine() != "aarch64":
        raise ValueError("the installed-image audit must run on ARM64")
    root = Path("/usr/share/neinos-kern")
    release = json.loads((root / "release.json").read_bytes())
    catalog = json.loads((root / "models/catalog.json").read_bytes())
    materials = json.loads((root / "wayfire-materials.json").read_bytes())
    lib = Path("/usr/lib/aarch64-linux-gnu")
    files = {
        Path("/usr/share/neinos-sprint3/design/kern-alpine.png"):
            "1da66b9b6763cde3fabae72209efed745a1d7a99088669782e09732ebe5b4e45",
        lib / "wayfire/libblur.so": materials["stock_plugin_sha256"],
        lib / "libwayfire-blur-base.so": materials["stock_base_sha256"],
        root / "models" / catalog["license"]["file"]: catalog["license"]["sha256"],
    }
    if "private_base_sha256" in materials:
        private = Path("/usr/lib/neinos/wayfire/refraction/libwayfire-blur-base.so")
        files[private] = materials["private_base_sha256"]
    expected_weights = set()
    if release["edition"] == "complete":
        model = next((m for m in catalog["models"] if m["automatic"] and m["id"] == release["model_id"]), None)
        if model is None:
            raise ValueError("Complete requires a selectable, pinned local model")
        path = root / "models" / model["filename"]
        if path.stat().st_size != model["bytes"]:
            raise ValueError("installed model length differs from catalog")
        expected_weights.add(path)
        files[path] = model["sha256"]
    elif release["edition"] != "core" or release["model_id"]:
        raise ValueError("unexpected Core or Complete model selection")
    if set((root / "models").glob("*.gguf")) != expected_weights:
        raise ValueError("unexpected installed model set in the bundled model directory")
    runtime = Path("/usr/lib/neinos/llama/llama-server")
    with runtime.open("rb") as stream:
        header = stream.read(20)
    if header[:6] != b"\x7fELF\x02\x01" or int.from_bytes(header[18:20], "little") != 183:
        raise ValueError("the local runtime is not little-endian ARM64")
    return {"release": release, "arm64_runtime": str(runtime),
            "files": {str(path): verify(path, sha) for path, sha in files.items()}}


if __name__ == "__main__":
    print("KERN_INSTALLED_FILES " + json.dumps(inspect(), sort_keys=True))
