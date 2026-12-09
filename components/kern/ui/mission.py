"""Read-only Mission Control snapshots of the authoritative Objective and maintenance journal."""
from pathlib import Path
import math
import os
import sqlite3
import time

from maintenance import Maintenance
from models import ModelError, ModelManager

GRANT_ROWS = 32
ATTEMPT_ROWS = 16
WORKER = str(Path(__file__).resolve().parents[1] / "_kern_worker.py").encode()


def process_counts(proc=Path("/proc")):
    """Count only visible same-user KERN processes matching the installed invocations."""
    try:
        children = list(proc.iterdir())
    except OSError:
        return {}
    if not (proc / "self").exists():
        return {}
    workers = servers = 0
    for entry in children:
        if not entry.name.isdecimal():
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            command = (entry / "comm").read_text().strip()
            if not (command.startswith("python") or command == "llama-server"):
                continue
            with (entry / "cmdline").open("rb") as stream:
                argv = stream.read(1024).split(b"\0")
        except (OSError, UnicodeError):
            continue
        if argv[1:5] == [b"-I", b"-B", b"-S", WORKER]:
            workers += 1
        elif (command == "llama-server" and len(argv) > 7 and argv[1] == b"--host"
              and argv[2].startswith(b"/tmp/kern-model-") and argv[5:7] == [b"--alias", b"kern"]):
            servers += 1
    return {"evaluators": workers, "synthesis_servers": servers}


def pressure(path=Path("/proc/pressure")):
    """Linux PSI avg10 for tasks stalled on each resource, in percent."""
    measured = {}
    for resource in ("cpu", "memory", "io"):
        try:
            line = next(line for line in (path / resource).read_text().splitlines() if line.startswith("some "))
            fields = dict(entry.split("=", 1) for entry in line.split()[1:])
            percent = float(fields["avg10"])
            if math.isfinite(percent) and 0 <= percent <= 100:
                measured[resource] = percent
        except (OSError, UnicodeError, KeyError, ValueError, StopIteration):
            continue
    return measured


def provider_label(manager):
    try:
        status = manager.status()
    except (ValueError, OSError, ModelError):
        return "Selection unavailable"
    selected = status["selected"]
    if selected == "disabled":
        return "Disabled"
    if selected == "remote":
        return (status.get("remote") or {}).get("model") or "Remote provider"
    for model in status["models"]:
        if model["id"] == selected:
            return model["name"] + ("" if model["installed"] else " · weights missing")
    return "Selection unavailable"


class MissionSource:
    def __init__(self, path=None, manager=None):
        self.maintenance = Maintenance(path)
        self.manager = manager if manager is not None else ModelManager()

    def snapshot(self):
        now = time.time()
        # The grant set, counts and history use one SQLite snapshot. This view
        # reads metadata only; authorization and result access stay with Store.
        with self.maintenance.store._connect() as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            objectives = db.execute("SELECT COUNT(*) FROM objective").fetchone()[0]
            state = ("CASE WHEN m.state IN ('waiting','running') AND m.expires_at <= ? "
                     "THEN 'expired' ELSE m.state END")
            counts = dict(db.execute(f"SELECT {state} AS state_now, COUNT(*) FROM maintenance m GROUP BY state_now", (now,)))
            grants = [dict(row) for row in db.execute(f"""
                SELECT m.target_id AS id, target.title, src.title AS source_title, m.source_key, m.target_field,
                       {state} AS state_now, m.remaining, m.expires_at, m.last_error,
                       m.last_source_revision, m.deadline_seconds, m.max_age_seconds, m.priority,
                       m.skipped_revision, src.revision AS source_revision
                FROM maintenance m
                JOIN objective target ON target.id=m.target_id JOIN objective src ON src.id=m.source_id
                ORDER BY CASE state_now WHEN 'running' THEN 0 WHEN 'waiting' THEN 1 ELSE 2 END,
                         target.title COLLATE NOCASE, target.id LIMIT ?
            """, (now, GRANT_ROWS))]
            attempts = [dict(row) for row in db.execute("""
                SELECT a.target_id AS id, target.title, a.state, a.source_revision, a.target_revision,
                       a.started, a.finished, a.dispatches, a.shared, a.detail, a.deadline_at, a.fresh_until
                FROM maintenance_attempt a JOIN objective target ON target.id=a.target_id
                ORDER BY a.started DESC, a.rowid DESC LIMIT ?
            """, (ATTEMPT_ROWS,))]
        return {"objectives": objectives, "counts": counts, "grant_count": sum(counts.values()),
                "grants": grants, "attempts": attempts, "observed_at": now,
                "dispatches": sum(row["dispatches"] for row in attempts),
                "shared": sum(row["shared"] for row in attempts),
                "rejected": sum(row["state"] in ("stale", "stale_lineage", "unauthorized", "late", "too_old") for row in attempts),
                "processes": process_counts(), "pressure": pressure(), "provider": provider_label(self.manager)}
