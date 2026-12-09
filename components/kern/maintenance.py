"""Bounded maintenance of saved Objective inputs from explicitly selected managed ports.

SQLite is the authority for source generations, grants, leases and publication.
A grant is limited to one typed source port, one input and pinned programs. The
private per-user database is one sharing domain. Revocation stops future reads
and publications. Already committed user-visible revisions remain in history.
"""

import argparse
import ctypes
import json
import os
from pathlib import Path
import select
import sys
import time
import uuid

if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parent))

from engine import Graph
import sandbox
from store import Store
import vektor

BATCH = 4
LEASE_SECONDS = 60
MAX_ACTIVE = 64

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


def _limit(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer between {low} and {high}")


def _program_version(record):
    return vektor.digest([record["evaluator"], record["program"]])


def _lineage(record, replaced_field=None):
    grants = record["provenance"].get("maintenance_grants", {})
    if record.get("managed_sources") and not grants:
        raise ValueError("review the source's managed data lineage")
    return {tuple(grant) for field, origins in grants.items() if field != replaced_field
            for grant in origins}


def _authorized(db, grants, now):
    if len(grants) >= MAX_ACTIVE:
        return False
    return all(db.execute("""SELECT 1 FROM maintenance WHERE target_id=? AND grant_id=?
                          AND expires_at>? AND state IN ('waiting','running','exhausted')""",
                          (*grant, now)).fetchone() for grant in grants)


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
        with self.store._connect() as db:
            db.executescript(_SCHEMA)

    def authorize(self, target_id, target_field, source_id, source_key, *, target_revision,
                  source_revision, max_runs=16, ttl_seconds=86400, min_interval=2):
        _limit(max_runs, 1, 128, "attempt budget")
        _limit(ttl_seconds, 1, 31 * 86400, "lifetime in seconds")
        _limit(min_interval, 1, 86400, "minimum interval in seconds")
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
            db.execute("""INSERT OR REPLACE INTO maintenance VALUES
                       (?,?,?,?,?,?,?,'waiting',?,?,?,0,0,'',NULL,0)""",
                       (target_id, target_field, source_id, source_key,
                        _program_version(source), _program_version(target),
                        uuid.uuid4().hex, max_runs, now + ttl_seconds, min_interval))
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
                                shared,detail FROM maintenance_attempt WHERE target_id=?
                                ORDER BY started DESC,rowid DESC LIMIT 8""", (target_id,))
            status["attempts"] = [dict(zip([c[0] for c in cursor.description], r)) for r in cursor]
            return status

    def _claim(self):
        jobs = []
        now = time.time()
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            # A crashed worker may have consumed an attempt, but cannot publish
            # from an old lease. Retrying deterministic calculation is safe.
            lost = db.execute("""SELECT target_id FROM maintenance WHERE state='running'
                                 AND (lease_until<=? OR expires_at<=?)""", (now, now)).fetchall()
            for (target_id,) in lost:
                self._cancel_attempt(db, target_id, "interrupted", now)
            db.execute("""UPDATE maintenance SET state=CASE WHEN expires_at<=? THEN 'expired'
                        WHEN remaining=0 THEN 'exhausted' ELSE 'waiting' END,
                        lease_until=0,attempt_id=NULL WHERE state IN ('waiting','running')
                        AND (expires_at<=? OR (state='running' AND lease_until<=?))""", (now, now, now))
            # Independent CLI/service processes share the same admission cap.
            running = db.execute("SELECT count(*) FROM maintenance WHERE state='running'").fetchone()[0]
            available_slots = max(0, BATCH - running)
            rows = db.execute("""SELECT m.target_id,m.target_field,m.source_id,m.source_key,
                            m.grant_id,m.target_program,m.source_program FROM maintenance m
                            JOIN objective s ON s.id=m.source_id WHERE m.state='waiting'
                            AND m.remaining>0 AND m.next_due<=? AND m.expires_at>?
                            AND s.revision>m.last_source_revision ORDER BY m.next_due,m.target_id
                            LIMIT ?""", (now, now, available_slots)).fetchall()
            for target_id, field, source_id, key, grant, target_program, source_program in rows:
                target = self.store._read(db, target_id)
                source = self.store._read(db, source_id)
                if (source["evaluator"] != vektor.EVALUATOR or target["evaluator"] != vektor.EVALUATOR
                        or _program_version(target) != target_program
                        or _program_version(source) != source_program):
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
                token = uuid.uuid4().hex
                db.execute("""UPDATE maintenance SET state='running',attempt_id=?,lease_until=?,
                            remaining=remaining-1,next_due=?+min_interval WHERE target_id=?""",
                           (token, now + LEASE_SECONDS, now, target_id))
                db.execute("""INSERT INTO maintenance_attempt
                            (id,target_id,grant_id,source_revision,target_revision,state,started,detail)
                            VALUES (?,?,?,?,?,'running',?,'')""",
                           (token, target_id, grant, source["revision"], target["revision"], now))
                db.execute("""DELETE FROM maintenance_attempt WHERE target_id=? AND id NOT IN
                            (SELECT id FROM maintenance_attempt WHERE target_id=?
                             ORDER BY started DESC,rowid DESC LIMIT 64)""", (target_id, target_id))
                value = source["values"][key] if key in source["values"] else source["results"][key]
                jobs.append((target, field, (source_id, source["revision"], key), value, grant, token, origins))
        return jobs

    def _finish(self, job, updated, error, counts, hits=()):
        target, field, source, _, grant, token, origins = job
        target_id = target["id"]
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            now = time.time()
            row = db.execute("""SELECT expires_at,lease_until,remaining FROM maintenance WHERE
                            target_id=? AND grant_id=? AND attempt_id=? AND state='running'""",
                             (target_id, grant, token)).fetchone()
            if not row:
                return "cancelled"
            expires, lease, remaining = row
            state = "waiting" if remaining else "exhausted"
            outcome = "committed"
            if expires <= now or lease <= now:
                outcome = "expired" if expires <= now else "interrupted"
                state = "expired" if expires <= now else state
            elif not _authorized(db, origins, now):
                outcome, state = "unauthorized", "suspended"
                error = "A predecessor grant expired or was withdrawn during execution"
            elif (db.execute("SELECT revision FROM objective WHERE id=?", (source[0],)).fetchone()
                  != (source[1],) or db.execute("SELECT revision FROM objective WHERE id=?",
                  (target_id,)).fetchone() != (target["revision"],)):
                outcome = "stale"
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
                    "target_field": field, "grant_id": grant, "attempt_id": token}}
                self.store._publish(db, updated, target["revision"])
            db.execute("""UPDATE maintenance SET state=?, last_source_revision=CASE WHEN ?='committed'
                        THEN ? ELSE last_source_revision END, last_error=?,attempt_id=NULL,lease_until=0
                        WHERE target_id=?""", (state, outcome, source[1], error, target_id))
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
            target, field, source, value, _, token, _ = job
            counts = [0, 0]
            hits = set()

            def dispatch(program, values):
                return _dispatch_batch(cache, target, field, source, program, values, counts, hits)

            updated = None
            error = ""
            try:
                updated = self.store._prepare_update(target, {field: value}, dispatch=dispatch,
                                                     field_versions={field: source})
            except ValueError as exc:
                error = str(exc)[:256] or "evaluation failed"
            outcome = self._finish(job, updated, error, counts, hits)
            outcomes.append({"target_id": target["id"], "attempt_id": token, "outcome": outcome,
                             "dispatches": counts[0], "shared": counts[1]})
        return outcomes

    def _wait_seconds(self):
        now = time.time()
        with self.store._connect() as db:
            row = db.execute("""SELECT min(t) FROM (
                SELECT min(expires_at) AS t FROM maintenance WHERE state IN ('waiting','running')
                UNION ALL SELECT min(lease_until) FROM maintenance WHERE state='running'
                UNION ALL SELECT min(next_due) FROM maintenance m JOIN objective s ON s.id=m.source_id
                    WHERE m.state='waiting' AND m.remaining>0 AND s.revision>m.last_source_revision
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
