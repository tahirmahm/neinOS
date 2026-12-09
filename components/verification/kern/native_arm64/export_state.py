"""Preserve the closed, generated revision 1 as a transfer fixture for a separate UEFI boot."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

home, out = (Path(arg) for arg in sys.argv[1:])
fixture = out / "transfer"
fixture.mkdir()
source = home / ".local/share/neinos/kern/objectives.sqlite3"
preference = (home / ".config/neinos-kern/model").read_bytes()
assert preference.strip() == b"disabled"
(fixture / "model").write_bytes(preference)
with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
    with closing(sqlite3.connect(fixture / "objectives.sqlite3")) as dest:
        db.backup(dest)
        dest.execute("PRAGMA journal_mode=DELETE")
        assert dest.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert dest.execute("SELECT COUNT(*) FROM objective").fetchone()[0] == 1
manifest = {name: hashlib.sha256((fixture / name).read_bytes()).hexdigest()
            for name in ("model", "objectives.sqlite3")}
(fixture / "sha256.json").write_text(json.dumps(manifest, indent=2) + "\n")
