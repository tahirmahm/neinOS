"""SQLite storage and revision fencing for native KERN Objectives."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import uuid

from engine import Graph, KINDS, MAX_LABEL_BYTES, MAX_NODES, additions, bounded_text
import composition
from literal_flight import LiteralFlight
import registry
import vektor

MAX_PROMPT_BYTES = 4096


class RevisionConflict(ValueError):
    """The client edited an older snapshot. Reload and review its current fields."""


def _timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _check_prompt(prompt):
    bounded_text(prompt, MAX_PROMPT_BYTES)
    if not prompt.strip():
        raise ValueError("the original request must contain text")


class Store:
    def __init__(self, path=None):
        if path is None:
            data = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
            path = Path(data) / "neinos" / "kern" / "objectives.sqlite3"
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise ValueError("the Objective database must be a user-owned regular file")
            if info.st_mode & 0o077:
                raise ValueError("the Objective database must be private to the current user")
        finally:
            os.close(fd)
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS objective (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, revision INTEGER NOT NULL,
                    updated_at TEXT NOT NULL, record BLOB NOT NULL, sha256 TEXT NOT NULL
                )
            """)

            db.execute("CREATE INDEX IF NOT EXISTS objective_updated ON objective(updated_at DESC,id)")
            registry.install(db)
            has_snapshots = db.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='objective_snapshot'"
            ).fetchone()
            db.execute("""CREATE TABLE IF NOT EXISTS objective_snapshot (
                owner TEXT NOT NULL, revision INTEGER NOT NULL, sha256 TEXT NOT NULL UNIQUE,
                record BLOB NOT NULL, PRIMARY KEY(owner,revision)) WITHOUT ROWID""")
            # Migrate Objectives saved before immutable definitions were introduced.
            old = db.execute("""SELECT id FROM objective o WHERE NOT EXISTS
                                (SELECT 1 FROM capability_version v WHERE v.owner=o.id)""").fetchall()
            for (owner,) in old:
                record = self._read(db, owner, verify_snapshot=False)
                record["capability"] = registry.binding(owner, 1, record["program"])
                registry.register(db, record)
                db.execute("UPDATE objective SET title=?,revision=?,updated_at=?,record=?,sha256=? WHERE id=?",
                           self._stored(record))
            if not has_snapshots:
                # A legacy database only has the current revision. Never invent older bytes.
                for (owner,) in db.execute("SELECT id FROM objective"):
                    self._read(db, owner, verify_snapshot=False)
                    self._archive(db, owner)

    @contextmanager
    def _connect(self):
        # Open per operation. UI workers and other sessions may share this Store.
        with closing(sqlite3.connect(self.path, timeout=5.0, isolation_level=None)) as db:
            db.execute("PRAGMA synchronous=FULL")
            with db:
                yield db

    @staticmethod
    def _read(db, objective_id, *, verify_snapshot=True):
        if type(objective_id) is not str or len(objective_id) > 64:
            raise ValueError("invalid Objective ID")
        row = db.execute(
            """SELECT o.record,o.sha256,o.revision,o.title,o.updated_at,
                      s.sha256=o.sha256 AND s.record=o.record
               FROM objective o LEFT JOIN objective_snapshot s ON s.owner=o.id AND s.revision=o.revision
               WHERE o.id=?""",
            (objective_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Objective was not found")
        blob, checksum, revision, title, updated, archived = row
        if verify_snapshot and not archived:
            raise ValueError("Objective snapshot checksum disagrees with its published revision")
        if hashlib.sha256(blob).hexdigest() != checksum:
            raise ValueError("Objective snapshot checksum mismatch")
        record = json.loads(blob)
        graph = Graph(record["program"])
        if (record["id"] != objective_id or record["revision"] != revision
                or record["program"]["title"] != title or record["updated_at"] != updated
                or record["values"].keys() != graph.fields.keys()):
            raise ValueError("Objective snapshot metadata mismatch")
        graph.inputs(record["values"])
        graph.check_results(record["results"])
        return record

    @staticmethod
    def _archive(db, owner):
        # The authoritative pointer and its immutable bytes become visible at the same commit.
        db.execute("""INSERT INTO objective_snapshot(owner,revision,sha256,record)
                      SELECT id,revision,sha256,record FROM objective WHERE id=?""", (owner,))

    def revision_receipts(self, owner, limit=8):
        if type(limit) is not int or not 1 <= limit <= 64:
            raise ValueError("request between 1 and 64 revision receipts")
        with self._connect() as db:
            db.execute("BEGIN")
            self._read(db, owner)
            rows = db.execute("""SELECT revision,sha256 FROM objective_snapshot WHERE owner=?
                                 ORDER BY revision DESC LIMIT ?""", (owner, limit))
            return [{"revision": revision, "sha256": sha} for revision, sha in rows]

    @staticmethod
    def _stored(record):
        blob = vektor.encode(record)
        return (record["program"]["title"], record["revision"], record["updated_at"],
                blob, hashlib.sha256(blob).hexdigest(), record["id"])

    def _lookup_results(self, graph, values, names):
        keys = registry.signatures(graph, values)
        with self._connect() as db:
            return registry.lookup_results(db, graph, {name: keys[name] for name in names})

    def _create(self, prompt, program, values, sources, links=()):
        now = _timestamp()
        values = Graph(program).inputs(values)
        with LiteralFlight(self.path, self._connect) as lookup:
            results, stamps, trace = vektor.execute(program, values, 1, lookup=lookup)
            owner = uuid.uuid4().hex
            record = {
                "id": owner, "prompt": prompt, "program": program,
                "created_at": now, "updated_at": now, "state": "ready", "revision": 1,
                "capability": registry.binding(owner, 1, program),
                "values": values, "results": results, "evaluator": vektor.EVALUATOR,
                "provenance": {"sources": sources, "links": list(links), "nodes": stamps}, "trace": trace,
            }
            return self._insert(record, sources)

    def _insert(self, record, sources=()):
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            for source in sources:
                row = db.execute("SELECT revision FROM objective WHERE id=?", (source["id"],)).fetchone()
                if row != (source["revision"],):
                    raise RevisionConflict("a source Objective changed during composition")
            db.execute(
                "INSERT INTO objective (title,revision,updated_at,record,sha256,id) VALUES (?,?,?,?,?,?)",
                self._stored(record),
            )
            self._archive(db, record["id"])
            registry.register(db, record)
            registry.publish_results(db, record)
        return record

    def create(self, prompt, program, values=None):
        _check_prompt(prompt)
        Graph(program)
        # Freeze the candidate before dispatching to an asynchronous child.
        program = json.loads(vektor.encode(program))
        return self._create(prompt, program, {} if values is None else values, [])

    def get(self, id):
        with self._connect() as db:
            record = self._read(db, id)
        # Reopening an up-to-date record is a read. Upgrading the evaluator
        # invalidates all saved values before they can be offered as current.
        if record["evaluator"] != vektor.EVALUATOR:
            return self._update(record, {})
        return record

    def list(self):
        with self._connect() as db:
            rows = db.execute("SELECT id,title,revision,updated_at FROM objective ORDER BY updated_at DESC,id")
            return [{"id": id, "title": title, "revision": revision, "updated_at": updated}
                    for id, title, revision, updated in rows]

    def search(self, text, limit=8):
        bounded_text(text, MAX_LABEL_BYTES)
        if type(limit) is not int or not 1 <= limit <= MAX_NODES:
            raise ValueError(f"search limit must be between 1 and {MAX_NODES}")
        with self._connect() as db:
            db.create_function("casefold", 1, str.casefold, deterministic=True)
            rows = db.execute("""SELECT id,title,revision,updated_at FROM objective
                                 WHERE instr(casefold(title),?)>0 ORDER BY updated_at DESC,id LIMIT ?""",
                              (text.strip().casefold(), limit))
            return [{"id": id, "title": title, "revision": revision, "updated_at": updated}
                    for id, title, revision, updated in rows]

    def _prepare_update(self, record, patch, *, dispatch=None, field_versions=None, lookup=None):
        graph = Graph(record["program"])
        values = graph.inputs(patch, base=record["values"])
        if (not field_versions and record["evaluator"] == vektor.EVALUATOR
                and vektor.encode(values) == vektor.encode(record["values"])):
            return record
        revision = record["revision"] + 1
        if dispatch or field_versions is not None or record.get("managed_sources"):
            lookup = None
        elif lookup is None:
            lookup = self._lookup_results
        results, stamps, trace = vektor.execute(record["program"], values, revision, previous=record,
                                                dispatch=dispatch, lookup=lookup, field_versions=field_versions)
        updated = {**record, "revision": revision, "values": values, "results": results,
                   "updated_at": _timestamp(), "evaluator": vektor.EVALUATOR, "trace": trace,
                   "provenance": {**record["provenance"], "nodes": stamps}}
        return updated

    def _publish(self, db, updated, expected_revision):
        if not db.in_transaction or updated["revision"] != expected_revision + 1:
            raise ValueError("publication requires a transaction and a single revision advance")
        changed = db.execute("""
            UPDATE objective SET title=?,revision=?,updated_at=?,record=?,sha256=?
            WHERE id=? AND revision=?
        """, self._stored(updated) + (expected_revision,))
        if changed.rowcount != 1:
            raise RevisionConflict("Objective changed during execution. Reload before editing.")
        self._archive(db, updated["id"])
        registry.register(db, updated)
        registry.publish_results(db, updated)

    def _update(self, record, patch):
        with LiteralFlight(self.path, self._connect) as lookup:
            updated = self._prepare_update(record, patch, lookup=lookup)
            if updated is not record:
                with self._connect() as db:
                    db.execute("BEGIN IMMEDIATE")
                    self._publish(db, updated, record["revision"])
            return updated

    def update(self, id, values, revision):
        with self._connect() as db:
            record = self._expect(db, id, revision)
        return self._update(record, values)

    def compose(self, title, objective_ids, links=None):
        bounded_text(title, MAX_LABEL_BYTES, label=True)
        if (type(objective_ids) not in (list, tuple) or not 2 <= len(objective_ids) <= MAX_NODES // 2
                or any(type(id) is not str for id in objective_ids)
                or len(set(objective_ids)) != len(objective_ids)):
            raise ValueError("choose two or more distinct source Objectives within the node budget")
        links = [] if links is None else links
        with self._connect() as db:
            db.execute("BEGIN")
            records = [self._read(db, id) for id in objective_ids]
        program, sources = composition.compile_sources(title, records, links)
        return self._create(title, program, {}, sources, links)

    def versions(self, id):
        with self._connect() as db:
            self._read(db, id)
            rows = db.execute("""SELECT version,created_at,program_sha256 FROM capability_version
                                 WHERE owner=? ORDER BY version DESC""", (id,))
            return [{"version": v, "created_at": date, "program_sha256": sha} for v, date, sha in rows]

    def lookup(self, input_kind=None, output_kind=None):
        for kind in (input_kind, output_kind):
            if kind is not None and kind not in KINDS:
                raise ValueError("unknown capability port type")
        matches = []
        with self._connect() as db:
            db.execute("BEGIN")
            for (owner,) in db.execute("SELECT id FROM objective ORDER BY title,id"):
                record = self._read(db, owner)
                if record.get("managed_sources"):
                    continue
                graph = Graph(record["program"])
                inputs = {name: graph.kinds[name] for name in graph.fields}
                outputs = {name: graph.kinds[name] for name in graph.outputs}
                if ((input_kind is None or input_kind in inputs.values())
                        and (output_kind is None or output_kind in outputs.values())):
                    matches.append({**record["capability"], "title": record["program"]["title"],
                                    "inputs": inputs, "outputs": outputs})
        return matches

    @staticmethod
    def _expect(db, id, revision):
        record = Store._read(db, id)
        if type(revision) is not int or record["revision"] != revision:
            raise RevisionConflict("Objective revision changed. Reload before editing.")
        return record

    def _replace_definition(self, record, program, version, values, deps):
        rev = record["revision"] + 1
        values = Graph(program).inputs(values)
        with LiteralFlight(self.path, self._connect) as flight:
            lookup = None if record.get("managed_sources") else flight
            results, stamps, trace = vektor.execute(program, values, rev, lookup=lookup,
                                                    field_versions=deps.get("managed_inputs"))
            updated = {**record, "program": program, "capability": registry.binding(record["id"], version, program),
                       "revision": rev, "values": values, "results": results, "updated_at": _timestamp(),
                       "evaluator": vektor.EVALUATOR, "trace": trace, "provenance": {**deps, "nodes": stamps}}
            with self._connect() as db:
                db.execute("BEGIN IMMEDIATE")
                self._publish(db, updated, record["revision"])
            return updated

    def apply_patch(self, id, patch, revision, values=None):
        with self._connect() as db:
            db.execute("BEGIN")
            record = self._expect(db, id, revision)
            (version,) = db.execute("SELECT MAX(version)+1 FROM capability_version WHERE owner=?", (id,)).fetchone()
        program = json.loads(vektor.encode(additions(record["program"], patch)))
        edits = {} if values is None else values
        Graph(program).inputs(edits)
        return self._replace_definition(record, program, version, {**record["values"], **edits},
                                        record["provenance"])

    def rollback(self, id, version, revision):
        if type(version) is not int or version < 1:
            raise ValueError("invalid capability version")
        with self._connect() as db:
            db.execute("BEGIN")
            record = self._expect(db, id, revision)
            if version == record["capability"]["version"]:
                return record
            program, deps, state = registry.version(db, id, version)
            values = state["values"]
        # Keep visible edited values where ports are compatible. Restore fields
        # absent from the current definition using the target version's saved data.
        graph = Graph(record["program"])
        for field in program["fields"]:
            name = field["id"]
            if graph.fields.get(name) == field:
                values[name] = record["values"][name]
                for key in ("managed_inputs", "maintenance_grants"):
                    current = record["provenance"].get(key, {})
                    if name in current:
                        state[key][name] = current[name]
                    else:
                        state[key].pop(name, None)
        if record.get("managed_sources"):
            for key in ("managed_inputs", "maintenance_grants"):
                deps[key] = state[key]
        return self._replace_definition(record, program, version, values, deps)
