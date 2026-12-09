#!/usr/bin/env python3
"""Stage Debian archives for guest dpkg and the calibrated Wayfire material manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request

HERE = Path(__file__).resolve().parent
STOCK_PLUGIN = "83f95c123fbe3a5020b5096fc08886135f5ea2ed1342b97ed1014ad4afa71339"
STOCK_BASE = "3a036d71f14ff834de6530160872a18b56c45b192880231bddbfa799be1b6612"
PRIVATE_BASE = "ef136117b845854455760387d23823937b154b0045cbae3a2454f4d383393dab"


def verify(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"SHA-256 mismatch for {path.name}")


def install(source, destination, mode=0o644):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as pending:
        pending_path = Path(pending.name)
        try:
            with source.open("rb") as stream:
                shutil.copyfileobj(stream, pending)
            pending.flush()
            pending_path.chmod(mode)
            pending_path.replace(destination)
        finally:
            pending_path.unlink(missing_ok=True)


def stage(opts):
    meta = {
        "schema": 1,
        "debian_wayfire": "0.9.0-5",
        "architecture": "arm64",
        "upstream_git": "15065ca1a2e3a596db3dbcba64823c5dee90f191",
        "stock_plugin_sha256": STOCK_PLUGIN,
        "stock_base_sha256": STOCK_BASE,
        "control": "neinos-optics/refraction",
        "calibration": "Debian 13 ARM64 Wayfire, GLES 3.2 virgl, host llvmpipe, 1440x900",
    }
    with tempfile.TemporaryDirectory() as working:
        scratch = Path(working)
        archives = []
        for entry in (HERE / "arm64-packages.sha256").read_text().splitlines():
            digest, pool_path = entry.split()
            name = Path(pool_path).name
            target = scratch / name
            if opts.debs:
                shutil.copyfile(opts.debs / name, target)
            else:
                url = "https://deb.debian.org/debian/" + pool_path
                with urllib.request.urlopen(url, timeout=60) as response, target.open("wb") as stream:
                    shutil.copyfileobj(response, stream)
            verify(target, digest)
            archives.append(target)
        private = opts.root / "usr/lib/neinos/wayfire/refraction/libwayfire-blur-base.so"
        if opts.private_base:
            library = scratch / private.name
            shutil.copyfile(opts.private_base, library)
            verify(library, PRIVATE_BASE)
            meta["private_base_sha256"] = PRIVATE_BASE
        elif private.exists():
            raise ValueError("An existing private material build is present in this stage. Supply its calibrated library or use a clean stage.")
        for source in archives:
            install(source, opts.root / "packages" / source.name)
        if opts.private_base:
            install(library, private, 0o755)
            install(HERE / "neinos-optics.xml", opts.root / "usr/share/wayfire/metadata/neinos-optics.xml")
            install(HERE / "LICENSE-Wayfire", opts.root / "usr/share/doc/neinos-kern/wayfire/LICENSE")
            install(HERE / "refract.patch", opts.root / "usr/share/doc/neinos-kern/wayfire/refract.patch")
        manifest = scratch / "wayfire-materials.json"
        manifest.write_text(json.dumps(meta, indent=2) + "\n")
        install(manifest, opts.root / "usr/share/neinos-kern" / manifest.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Unpacked output stage")
    parser.add_argument("--debs", type=Path, help="Use these local pinned .deb files instead of HTTPS")
    parser.add_argument("--private-base", type=Path, help="Include the tested optional ARM64 refracting build")
    stage(parser.parse_args())
