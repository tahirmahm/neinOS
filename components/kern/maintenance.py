"""Bounded maintenance of saved Objective inputs from explicitly selected managed ports.

SQLite is the authority for source generations, grants, leases and publication.
A grant is limited to one typed source port, one input and pinned programs. The
private per-user database is one sharing domain. Revocation stops future reads
and publications. Already committed user-visible revisions remain in history.
"""

import argparse
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import select
import sys
import time
import uuid
from typing import NamedTuple

if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parent))

from engine import Graph
import observation_closure
import sandbox
from store import Store
import vektor

BATCH = 4
LEASE_SECONDS = 60
MAX_ACTIVE = 64
MAX_BYPASSES = 3
MAX_WINDOW_SECONDS = 31 * 86400

# Append columns in a single migration transaction. NULL removes the relative
# time constraint and retains the original semantics for existing grants.
_COLUMNS = {
    "maintenance": {"issued_at": "REAL NOT NULL DEFAULT 0", "deadline_seconds": "INTEGER",
                    "max_age_seconds": "INTEGER", "priority": "INTEGER NOT NULL DEFAULT 0",
                    "bypasses": "INTEGER NOT NULL DEFAULT 0", "skipped_revision": "INTEGER NOT NULL DEFAULT 0",
                    "skipped_target_revision": "INTEGER NOT NULL DEFAULT 0"},
    "maintenance_attempt": {"deadline_at": "REAL", "fresh_until": "REAL",
                            "boot": "TEXT", "started_boottime": "REAL"},
}


_SCHEMA = """
CREATE TABLE IF NOT EXISTS maintenance (
    target_id TEXT PRIMARY KEY, target_field TEXT NOT NULL, source_id TEXT NOT NULL,
    source_key TEXT NOT NULL, source_program TEXT NOT NULL, target_program TEXT NOT NULL,
    grant_id TEXT NOT NULL, state TEXT NOT NULL, remaining INTEGER NOT NULL,
    expires_at REAL NOT NULL, min_interval INTEGER NOT NULL, next_due REAL NOT NULL,
    last_source_revision INTEGER NOT NULL, last_error TEXT NOT NULL,
    attempt_id TEXT, lease_until REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS maintenance_source ON maintenance(source_id);
CREATE TABLE IF NOT EXISTS maintenance_attempt (
    id TEXT PRIMARY KEY, target_id TEXT NOT NULL, grant_id TEXT NOT NULL,
    source_revision INTEGER NOT NULL, target_revision INTEGER NOT NULL,
    state TEXT NOT NULL, started REAL NOT NULL, finished REAL, detail TEXT NOT NULL,
    dispatches INTEGER NOT NULL DEFAULT 0, shared INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS maintenance_history ON maintenance_attempt(target_id, started);
"""


class Activation(NamedTuple):
    target: dict
    field: str
    source: tuple
    value: object
    grant: str
    token: str
    origins: set
    deadline: float | None
    fresh_until: float | None
    observations: dict | None


# A missed time window is terminal for that source revision. A stale
# lineage can also be repaired by replacing a retained input on the target.
_CHANGED = """s.revision>m.last_source_revision AND (s.revision>m.skipped_revision
              OR (m.skipped_target_revision>0 AND t.revision>m.skipped_target_revision))"""


def _limit(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer between {low} and {high}")


def _boottime():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def _policy_outcome(deadline, fresh_until, now):
    if fresh_until is not None and now >= fresh_until:
        return "too_old"
    if deadline is not None and now >= deadline:
        return "late"
    return None


def _rank(row):
    # Three missed admissions put an eligible grant ahead of unaged work.
    # Among aged jobs, service the longest bypassed first. Budgets, leases,
    # revocation and expiry always take precedence over queue priority.
    aging = row["bypasses"]
    horizon = min((end for end in (row["deadline_at"], row["fresh_until"]) if end is not None),
                  default=float("inf"))
    return (0 if aging >= MAX_BYPASSES else 1, -aging if aging >= MAX_BYPASSES else 0,
            horizon, -row["priority"], row["next_due"], row["target_id"])


def _program_version(record):
    return vektor.digest([record["evaluator"], record["program"]])


def _lineage(record, replaced_field=None):
    grants = record["provenance"].get("maintenance_grants", {})
    if record.get("managed_sources") and not grants:
        raise ValueError("review the source's managed data lineage")
    return {tuple(grant) for field, origins in grants.items() if field != replaced_field
            for grant in origins}


def _authority_until(db, grants):
    if len(grants) >= MAX_ACTIVE:
        return 0
    limit = float("inf")
    for grant in grants:
        row = db.execute("""SELECT expires_at FROM maintenance WHERE target_id=? AND grant_id=?
                            AND state IN ('waiting','running','exhausted')""", grant).fetchone()
        if row is None:
            return 0
        limit = min(limit, row[0])
    return limit


def _authorized(db, grants, now):
    return now < _authority_until(db, grants)


def _dispatch_batch(cache, target, binding, source, program, values, counts, hits):
    """Share exact pure expressions, including a common part of different DAGs."""
    graph = Graph(program)
    inputs = graph.inputs(values)
    signatures = {}
    prior = target["provenance"]
    for name in graph.fields:
        # A retained result at the boundary of a repair has its own lineage.
        # User literals are private to the account; a managed input additionally
        # binds its observation. Unknown old managed lineage stays target-local.
        origin = prior.get("managed_inputs", {}).get(name)
        if name == binding:
            origin = source
        elif name in target["results"]:
            origin = prior["nodes"][name]["validity_sha256"]
        elif target.get("managed_sources") and "managed_inputs" not in prior:
            origin = target["id"]
        signatures[name] = vektor.digest(["input", graph.kinds[name], inputs[name], origin])
    results = {}
    missing = set()
    for name in graph.order:
        node = graph.outputs[name]
        signature = vektor.digest([os.getuid(), vektor.EVALUATOR, source, node["op"],
                                   graph.kinds[name], [signatures[arg] for arg in node["args"]]])
        signatures[name] = signature
        if signature in cache:
            results[name] = cache[signature]
            counts[1] += 1
            hits.add(name)
        else:
            missing.add(name)
    if missing:
        if len(missing) != len(graph.outputs):
            boundary = sorted({arg for name in missing for arg in graph.outputs[name]["args"]
                               if arg not in missing})
            program = vektor._repair_program(program, graph, missing, boundary)
            known = {**inputs, **results}
            values = {name: known[name] for name in boundary}
        counts[0] += 1
        computed = sandbox.run(program, values)
        Graph(program).check_results(computed)
        results.update(computed)
    graph.check_results(results)
    for name in missing:
        cache[signatures[name]] = results[name]
    return results


class Maintenance:
    def __init__(self, path=None):
        self.store = Store(path)
        # A lease belongs to one boot. Active lifetimes also use a clock
        # including suspend time, across processes in that boot.
        self.boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with self.store._connect() as db:
            db.executescript(_SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            for table, additions in _COLUMNS.items():
                existing = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
                for name, definition in additions.items():
                    if name not in existing:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    def authorize(self, target_id, target_field, source_id, source_key, *, target_revision,
                  source_revision, max_runs=16, ttl_seconds=86400, min_interval=2,
                  deadline_seconds=None, max_age_seconds=None, priority=0):
        _limit(max_runs, 1, 128, "attempt budget")
        _limit(ttl_seconds, 1, 31 * 86400, "lifetime in seconds")
        _limit(min_interval, 1, 86400, "minimum interval in seconds")
        for name, value in (("deadline", deadline_seconds), ("maximum source age", max_age_seconds)):
            if value is not None:
                _limit(value, 1, MAX_WINDOW_SECONDS, name)
        _limit(priority, 0, 1, "priority")
        if type(target_revision) is not int or type(source_revision) is not int:
            raise ValueError("review both Objective revisions before authorizing")
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            target = self.store._read(db, target_id)
            source = self.store._read(db, source_id)
            if target["revision"] != target_revision or source["revision"] != source_revision:
                raise ValueError("an Objective changed; reload both before authorizing")
            if source["evaluator"] != vektor.EVALUATOR or target["evaluator"] != vektor.EVALUATOR:
                raise ValueError("reopen both Objectives in the current evaluator before authorizing")
            tg, sg = Graph(target["program"]), Graph(source["program"])
            if (type(target_field) is not str or type(source_key) is not str
                    or target_field not in tg.fields or source_key not in sg.kinds
                    or tg.kinds[target_field] != sg.kinds[source_key]):
                raise ValueError("select a source port matching the destination input type")
            now = time.time()
            origins = _lineage(source) | _lineage(target, target_field)
            if not _authorized(db, origins, now):
                raise ValueError("a managed predecessor grant is inactive or expired")
            if any(owner == target_id for owner, _ in origins):
                raise ValueError("the new grant would invalidate another protected input")
            active = ("state IN ('waiting','running') AND expires_at>? "
                      "AND target_id!=?")
            if db.execute(f"SELECT count(*) FROM maintenance WHERE {active}",
                          (now, target_id)).fetchone()[0] >= MAX_ACTIVE:
                raise ValueError("active maintenance grant limit reached")
            cycle = db.execute(f"""
                WITH RECURSIVE reach(id) AS (
                    SELECT ? UNION SELECT m.target_id FROM maintenance m JOIN reach
                    ON m.source_id=reach.id WHERE {active}
                ) SELECT 1 FROM reach WHERE id=?
            """, (target_id, now, target_id, source_id)).fetchone()
            if cycle:
                raise ValueError("maintenance cannot form a dependency cycle")
            self._cancel_attempt(db, target_id, "replaced", now)
            db.execute("""INSERT OR REPLACE INTO maintenance
                       (target_id,target_field,source_id,source_key,source_program,target_program,
                        grant_id,state,remaining,expires_at,min_interval,next_due,last_source_revision,
                        last_error,attempt_id,lease_until,issued_at,deadline_seconds,max_age_seconds,priority)
                       VALUES (?,?,?,?,?,?,?,'waiting',?,?,?,0,0,'',NULL,0,?,?,?,?)""",
                       (target_id, target_field, source_id, source_key,
                        _program_version(source), _program_version(target),
                        uuid.uuid4().hex, max_runs, now + ttl_seconds, min_interval,
                        now, deadline_seconds, max_age_seconds, priority))
        return self.status(target_id)

    @staticmethod
    def _cancel_attempt(db, target_id, reason, now):
        db.execute("""UPDATE maintenance_attempt SET state=?, finished=? WHERE id=(
            SELECT attempt_id FROM maintenance WHERE target_id=?) AND state='running'""",
                   (reason, now, target_id))

    def _stop(self, target_id, state):
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._cancel_attempt(db, target_id, state, time.time())
            row = db.execute("""UPDATE maintenance SET state=?, attempt_id=NULL, lease_until=0
                                WHERE target_id=? AND state!='revoked'""", (state, target_id))
            if not row.rowcount and not db.execute("SELECT 1 FROM maintenance WHERE target_id=?",
                                                   (target_id,)).fetchone():
                raise ValueError("maintenance grant not found")
        return self.status(target_id)

    def suspend(self, target_id):
        return self._stop(target_id, "suspended")

    def revoke(self, target_id):
        return self._stop(target_id, "revoked")

    def status(self, target_id):
        with self.store._connect() as db:
            cursor = db.execute("SELECT * FROM maintenance WHERE target_id=?", (target_id,))
            row = cursor.fetchone()
            if not row:
                return None
            status = dict(zip([column[0] for column in cursor.description], row))
            if status["state"] in ("waiting", "running") and status["expires_at"] <= time.time():
                status["state"] = "expired"
            cursor = db.execute("""SELECT id,state,source_revision,target_revision,dispatches,
                                shared,detail,started,finished,deadline_at,fresh_until FROM maintenance_attempt WHERE target_id=?
                                ORDER BY started DESC,rowid DESC LIMIT 8""", (target_id,))
            status["attempts"] = [dict(zip([c[0] for c in cursor.description], r)) for r in cursor]
            return status

    def _claim(self):
        jobs = []
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            now, boot_now = time.time(), _boottime()
            # A crashed worker may have consumed an attempt, but cannot publish
            # from an old lease. Retrying deterministic calculation is safe.
            lost = db.execute("""SELECT m.target_id FROM maintenance m
                                 LEFT JOIN maintenance_attempt a ON a.id=m.attempt_id
                                 WHERE m.state='running' AND (m.lease_until<=? OR m.expires_at<=?
                                 OR (a.boot IS NOT NULL AND (a.boot!=? OR a.started_boottime+?<=?)))""",
                              (now, now, self.boot, LEASE_SECONDS, boot_now)).fetchall()
            for (target_id,) in lost:
                self._cancel_attempt(db, target_id, "interrupted", now)
                db.execute("""UPDATE maintenance SET state=CASE WHEN expires_at<=? THEN 'expired'
                              WHEN remaining=0 THEN 'exhausted' ELSE 'waiting' END,
                              lease_until=0,attempt_id=NULL WHERE target_id=?""", (now, target_id))
            db.execute("""UPDATE maintenance SET state='expired' WHERE state='waiting'
                          AND expires_at<=?""", (now,))
            # Independent CLI/service processes share the same admission cap.
            running = db.execute("SELECT count(*) FROM maintenance WHERE state='running'").fetchone()[0]
            available_slots = max(0, BATCH - running)
            if not available_slots:
                return jobs
            cursor = db.execute(f"""SELECT m.target_id,m.target_field,m.source_id,m.source_key,
                            m.grant_id,m.target_program,m.source_program,m.priority,m.bypasses,
                            m.next_due,m.deadline_seconds,m.max_age_seconds,m.issued_at,s.updated_at
                            FROM maintenance m JOIN objective s ON s.id=m.source_id JOIN objective t ON t.id=m.target_id
                            WHERE m.state='waiting' AND m.remaining>0 AND m.next_due<=? AND m.expires_at>?
                            AND {_CHANGED}
                            ORDER BY m.next_due,m.target_id""", (now, now))
            names = [col[0] for col in cursor.description]
            candidates = []
            prioritized = False
            for values in cursor.fetchall():
                row = dict(zip(names, values))
                observed = datetime.fromisoformat(row["updated_at"]).timestamp()
                deadline, age = row["deadline_seconds"], row["max_age_seconds"]
                release = max(observed, row["issued_at"])
                if (deadline is not None or age is not None) and now < release:
                    # Clock moved behind the reviewed grant or source record.
                    # Defer without spending its budget until the recorded UTC.
                    db.execute("UPDATE maintenance SET next_due=? WHERE target_id=?", (release, row["target_id"]))
                    continue
                row["deadline_at"] = None if deadline is None else release + deadline
                row["fresh_until"] = None if age is None else observed + age
                prioritized |= deadline is not None or age is not None or row["priority"] != 0
                candidates.append(row)
            if prioritized:
                candidates.sort(key=_rank)
                db.executemany("UPDATE maintenance SET bypasses=bypasses+1 WHERE target_id=?",
                               [(row["target_id"],) for row in candidates[available_slots:]])
            for row in candidates[:available_slots]:
                target_id, field = row["target_id"], row["target_field"]
                source_id, key = row["source_id"], row["source_key"]
                grant = row["grant_id"]
                target = self.store._read(db, target_id)
                source = self.store._read(db, source_id)
                if (source["evaluator"] != vektor.EVALUATOR or target["evaluator"] != vektor.EVALUATOR
                        or _program_version(target) != row["target_program"]
                        or _program_version(source) != row["source_program"]):
                    db.execute("""UPDATE maintenance SET state='suspended',last_error=?
                                  WHERE target_id=?""", ("Program changed; review authorization", target_id))
                    continue
                try:
                    origins = _lineage(source) | _lineage(target, field)
                    available = _authorized(db, origins, now)
                except ValueError:
                    available = False
                if not available:
                    db.execute("""UPDATE maintenance SET state='suspended',last_error=?
                                  WHERE target_id=?""", ("A predecessor grant is inactive", target_id))
                    continue
                try:
                    observations, oldest = observation_closure.capture(db, source, target, field)
                    if row["max_age_seconds"] is not None:
                        row["fresh_until"] = min(row["fresh_until"], oldest + row["max_age_seconds"])
                except ValueError:
                    observations = None
                token = uuid.uuid4().hex
                db.execute("""UPDATE maintenance SET state='running',attempt_id=?,lease_until=?,
                            remaining=remaining-1,bypasses=0,next_due=?+min_interval WHERE target_id=?""",
                           (token, now + LEASE_SECONDS, now, target_id))
                db.execute("""INSERT INTO maintenance_attempt
                            (id,target_id,grant_id,source_revision,target_revision,state,started,detail,
                             deadline_at,fresh_until,boot,started_boottime)
                            VALUES (?,?,?,?,?,'running',?,'',?,?,?,?)""",
                           (token, target_id, grant, source["revision"], target["revision"], now,
                             row["deadline_at"], row["fresh_until"], self.boot, boot_now))
                db.execute("""DELETE FROM maintenance_attempt WHERE target_id=? AND id NOT IN
                            (SELECT id FROM maintenance_attempt WHERE target_id=?
                             ORDER BY started DESC,rowid DESC LIMIT 64)""", (target_id, target_id))
                value = source["values"][key] if key in source["values"] else source["results"][key]
                jobs.append(Activation(target, field, (source_id, source["revision"], key), value, grant, token,
                                       origins, row["deadline_at"], row["fresh_until"], observations))
        return jobs

    def _finish(self, job, updated, error, counts, hits=(), observed_limit=None):
        target, field, source = job.target, job.field, job.source
        grant, token, origins = job.grant, job.token, job.origins
        target_id = target["id"]
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT m.expires_at,m.lease_until,m.remaining,a.deadline_at,a.fresh_until,
                            a.started,a.boot,a.started_boottime
                            FROM maintenance m JOIN maintenance_attempt a ON a.id=m.attempt_id
                            WHERE m.target_id=? AND m.grant_id=? AND m.attempt_id=? AND m.state='running'""",
                             (target_id, grant, token)).fetchone()
            if not row:
                # The grant can be revoked while its worker is active. Retain
                # reported physical work on the old journal entry only.
                db.execute("""UPDATE maintenance_attempt SET dispatches=max(dispatches,?),shared=max(shared,?)
                              WHERE id=? AND target_id=? AND grant_id=?
                              AND state IN ('revoked','replaced','suspended','interrupted')""",
                           (*counts, token, target_id, grant))
                return "cancelled"
            expires, lease, remaining, deadline, fresh_until, started, boot, boot_start = row
            def fence_time():
                if boot == self.boot and boot_start is not None:
                    return max(time.time(), started + max(0, _boottime() - boot_start))
                return time.time()

            now = fence_time()
            state = "waiting" if remaining else "exhausted"
            outcome = "committed"
            if expires <= now or lease <= now or (boot is not None and boot != self.boot):
                outcome = "expired" if expires <= now else "interrupted"
                state = "expired" if expires <= now else state
            elif not _authorized(db, origins, now):
                outcome, state = "unauthorized", "suspended"
                error = "A predecessor grant expired or was withdrawn during execution"
            elif (db.execute("SELECT revision FROM objective WHERE id=?", (source[0],)).fetchone()
                  != (source[1],) or db.execute("SELECT revision FROM objective WHERE id=?",
                  (target_id,)).fetchone() != (target["revision"],)):
                outcome = "stale"
            elif job.observations is None or not observation_closure.current(db, job.observations):
                outcome = "stale_lineage"
                error = "An input depends on an older managed revision. Waiting for the source or target to change."
            elif missed := (observed_limit or _policy_outcome(deadline, fresh_until, now)):
                outcome = missed
            elif error:
                # Explicit reauthorization is required after a semantic failure.
                outcome, state = "failed", "failed"
            else:
                # The ordinary store propagates this flag to edits and
                # compositions and excludes them from literal-only caches.
                updated["managed_sources"] = True
                updated["trace"] = {**updated["trace"], "dispatches": counts[0],
                                    "shared": sorted(hits),
                                    "recomputed": [name for name in updated["trace"]["recomputed"]
                                                   if name not in hits]}
                inputs = {**updated["provenance"].get("managed_inputs", {}), field: source}
                grants = {**updated["provenance"].get("maintenance_grants", {}),
                          field: sorted(origins | {(target_id, grant)})}
                updated["provenance"] = {**updated["provenance"], "managed_inputs": inputs,
                    "maintenance_grants": grants, "maintenance": {
                    "source_id": source[0], "source_revision": source[1], "source_key": source[2],
                    "target_field": field, "grant_id": grant, "attempt_id": token,
                    "checked_generations": job.observations}}
                # Expensive serialization and registry publication can cross the
                # horizon while holding the writer lock. Fence the staged writes
                # at the decision point, including predecessor grant expiry.
                db.execute("SAVEPOINT candidate")
                self.store._publish(db, updated, target["revision"])
                # Grant versions and source rows cannot change underneath this
                # writer. Sample time after reading their last expiry.
                authorized_until = _authority_until(db, origins)
                now = fence_time()
                if now >= expires:
                    outcome, state = "expired", "expired"
                elif now >= lease:
                    outcome = "interrupted"
                elif now >= authorized_until:
                    outcome, state, error = "unauthorized", "suspended", "A predecessor grant expired"
                else:
                    outcome = _policy_outcome(deadline, fresh_until, now) or "committed"
                if outcome != "committed":
                    db.execute("ROLLBACK TO candidate")
                db.execute("RELEASE candidate")
            if outcome in ("late", "too_old"):
                error = ("The revision missed its update deadline" if outcome == "late"
                         else "The source revision exceeded its permitted age")
            db.execute("""UPDATE maintenance SET state=?, last_source_revision=CASE WHEN ?='committed'
                        THEN ? ELSE last_source_revision END, skipped_revision=CASE WHEN ? IN ('late','too_old','stale_lineage')
                        THEN ? ELSE skipped_revision END, skipped_target_revision=CASE
                        WHEN ?='stale_lineage' THEN ? ELSE 0 END, last_error=?,attempt_id=NULL,lease_until=0
                        WHERE target_id=?""", (state, outcome, source[1], outcome, source[1], outcome,
                                               target["revision"], error, target_id))
            db.execute("""UPDATE maintenance_attempt SET state=?,finished=?,detail=?,dispatches=?,shared=?
                        WHERE id=?""", (outcome, now, error, *counts, token))
        return outcome

    def run_once(self):
        # The cache lives for this batch only. Never share across source
        # generations, ports, users or evaluator semantics. Each beneficiary
        # still needs its own valid grant and successful publication fence.
        cache = {}
        outcomes = []
        for job in self._claim():
            target, field, source = job.target, job.field, job.source
            counts = [0, 0]
            hits = set()

            def dispatch(program, values):
                return _dispatch_batch(cache, target, field, source, program, values, counts, hits)

            updated = None
            error = ""
            observed_limit = _policy_outcome(job.deadline, job.fresh_until, time.time())
            try:
                if job.observations is not None and not observed_limit:
                    updated = self.store._prepare_update(target, {field: job.value}, dispatch=dispatch,
                                                         field_versions={field: source})
            except ValueError as exc:
                error = str(exc)[:256] or "evaluation failed"
            outcome = self._finish(job, updated, error, counts, hits, observed_limit)
            outcomes.append({"target_id": target["id"], "attempt_id": job.token, "outcome": outcome,
                             "dispatches": counts[0], "shared": counts[1]})
        return outcomes

    def _wait_seconds(self):
        now = time.time()
        with self.store._connect() as db:
            row = db.execute(f"""SELECT min(t) FROM (
                SELECT min(expires_at) AS t FROM maintenance WHERE state IN ('waiting','running')
                UNION ALL SELECT min(lease_until) FROM maintenance WHERE state='running'
                UNION ALL SELECT min(next_due) FROM maintenance m JOIN objective s ON s.id=m.source_id
                    JOIN objective t ON t.id=m.target_id
                    WHERE m.state='waiting' AND m.remaining>0 AND {_CHANGED}
                    AND (SELECT count(*) FROM maintenance WHERE state='running')<?
            )""", (BATCH,)).fetchone()
        return max(0.0, min(60.0, row[0] - now)) if row[0] is not None else 60.0

    def serve(self):
        # Watch the directory so WAL writes and replaced SQLite journals wake
        # the worker. Events are only hints: each activation checks committed
        # database state. Register before the first scan to avoid missed writes.
        libc = ctypes.CDLL(None, use_errno=True)
        libc.inotify_init1.argtypes = [ctypes.c_int]
        libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
        fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
        if fd < 0:
            raise OSError(ctypes.get_errno(), "could not monitor Objective database")
        try:
            # IN_MODIFY | IN_MOVED_TO | IN_DELETE_SELF | IN_MOVE_SELF
            if libc.inotify_add_watch(fd, os.fsencode(self.store.path.parent), 0x00000c82) < 0:
                raise OSError(ctypes.get_errno(), "could not watch Objective database directory")
            while True:
                self.run_once()
                if select.select([fd], [], [], self._wait_seconds())[0]:
                    os.read(fd, 65536)
        finally:
            os.close(fd)


def main():
    parser = argparse.ArgumentParser(description="Maintain authorized Objective inputs from saved ports")
    parser.add_argument("--database", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("serve", help="watch the managed database until stopped")
    commands.add_parser("run-once", help="process one bounded batch of due work")
    for name in ("status", "suspend", "revoke"):
        commands.add_parser(name).add_argument("target_id")
    auth = commands.add_parser("authorize")
    for name in ("target_id", "target_field", "source_id", "source_key"):
        auth.add_argument(name)
    auth.add_argument("--target-revision", type=int, required=True)
    auth.add_argument("--source-revision", type=int, required=True)
    auth.add_argument("--max-runs", type=int, default=16)
    auth.add_argument("--ttl-seconds", type=int, default=86400)
    auth.add_argument("--min-interval", type=int, default=2)
    auth.add_argument("--deadline-seconds", type=int)
    auth.add_argument("--max-age-seconds", type=int)
    auth.add_argument("--priority", type=int, choices=(0, 1), default=0)
    options = vars(parser.parse_args())
    maintenance = Maintenance(options.pop("database"))
    command = options.pop("command")
    if command == "serve":
        maintenance.serve()
        return
    result = getattr(maintenance, command.replace("-", "_"))(**options)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
