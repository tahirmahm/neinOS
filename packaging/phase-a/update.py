#!/usr/bin/python3
"""Install or roll back the Phase A desktop files on EC2."""
import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile

BASE = "957a189f2b1e60f70b5fa90a8569c97f2322ec46"


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def write(path, data, mode):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(data)
            out.flush()
            os.fchmod(out.fileno(), mode)
            os.fsync(out.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def main(root=Path("/")):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "rollback"])
    args = parser.parse_args()
    if root == Path("/") and os.geteuid():
        raise SystemExit("Use sh phase-a.sh install or rollback from the signed-in desktop account.")
    try:
        version = json.loads((root / "usr/share/neinos-kern/release.json").read_text())
    except (OSError, ValueError):
        raise SystemExit("KERN EC2 release metadata is missing or unreadable.")
    if version.get("source_commit") != BASE:
        raise SystemExit("This update requires the EC2 installation. No files changed.")
    state = root / "var/lib/neinos-phase-a"
    state.mkdir(mode=0o700, exist_ok=True)
    lock = (state / "lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX)
    journal = state / "originals.json"
    if args.action == "install":
        if journal.exists():
            raise SystemExit("An update is already recorded. Roll it back before installing again.")
        entries = json.loads(Path(__file__).with_name("payload.json").read_bytes())
        for entry in entries:
            path = root / entry["path"]
            if not path.is_relative_to(root / "usr") or path.resolve() != path:
                raise SystemExit(f"Unexpected destination {path}")
            old = path.read_bytes() if path.exists() else None
            if digest(old) != entry["base"]:
                raise SystemExit(f"Existing file differs from EC2: {path}. No files changed.")
            entry["original"] = base64.b64encode(old).decode() if old is not None else None
            entry["old_mode"] = path.stat().st_mode & 0o777 if old is not None else 0
        write(journal, json.dumps(entries).encode(), 0o600)
        for e in entries:
            write(root / e["path"], base64.b64decode(e["new"]), e["mode"])
    else:
        if not journal.exists():
            raise SystemExit("There is no recorded update.")
        entries = json.loads(journal.read_bytes())
        for e in entries:
            path = root / e["path"]
            current = digest(path.read_bytes()) if path.exists() else None
            if current not in (e["base"], digest(base64.b64decode(e["new"]))):
                raise SystemExit(f"Preserving a subsequently modified file: {path}.")
        for e in reversed(entries):
            old = e["original"]
            write(root / e["path"], base64.b64decode(old) if old is not None else None, e["old_mode"])
        journal.unlink()
    print("Done. Log out and back in, or restart the guest, to reload the desktop.")


if __name__ == "__main__":
    main()
