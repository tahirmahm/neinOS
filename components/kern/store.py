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

from engine import Graph, MAX_LABEL_BYTES, MAX_NODES, bounded_text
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
            db.execute("""
                CREATE TABLE IF NOT EXISTS objective (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, revision INTEGER NOT NULL,
                    updated_at TEXT NOT NULL, record BLOB NOT NULL, sha256 TEXT NOT NULL
                )
            """)

    @contextmanager
    def _connect(self):
        # Open per operation. UI workers and other sessions may share this Store.
        with closing(sqlite3.connect(self.path, timeout=5.0, isolation_level=None)) as db:
            db.execute("PRAGMA synchronous=FULL")
            with db:
                yield db

    @staticmethod
    def _read(db, objective_id):
        if type(objective_id) is not str or len(objective_id) > 64:
            raise ValueError("invalid Objective ID")
        row = db.execute(
            "SELECT record, sha256, revision, title, updated_at FROM objective WHERE id=?",
            (objective_id,),
        ).fetchone()
        if row is None:
            raise ValueError("Objective was not found")
        blob, checksum, revision, title, updated = row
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
    def _stored(record):
        blob = vektor.encode(record)
        return (record["program"]["title"], record["revision"], record["updated_at"],
                blob, hashlib.sha256(blob).hexdigest(), record["id"])

    @staticmethod
    def _new(prompt, program, values, sources):
        now = _timestamp()
        values = Graph(program).inputs(values)
        results, stamps, trace = vektor.execute(program, values, 1)
        return {
            "id": uuid.uuid4().hex, "prompt": prompt, "program": program,
            "created_at": now, "updated_at": now, "state": "ready", "revision": 1,
            "values": values, "results": results, "evaluator": vektor.EVALUATOR,
            "provenance": {"sources": sources, "nodes": stamps}, "trace": trace,
        }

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
        return record

    def create(self, prompt, program):
        _check_prompt(prompt)
        Graph(program)
        # Freeze the candidate before dispatching to an asynchronous child.
        program = json.loads(vektor.encode(program))
        return self._insert(self._new(prompt, program, {}, []))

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

    def _update(self, record, patch):
        graph = Graph(record["program"])
        graph.inputs(patch)
        values = {**record["values"], **patch}
        if (record["evaluator"] == vektor.EVALUATOR
                and vektor.encode(values) == vektor.encode(record["values"])):
            return record
        revision = record["revision"] + 1
        results, stamps, trace = vektor.execute(record["program"], values, revision, previous=record)
        updated = {**record, "revision": revision, "values": values, "results": results,
                   "updated_at": _timestamp(), "evaluator": vektor.EVALUATOR, "trace": trace,
                   "provenance": {**record["provenance"], "nodes": stamps}}
        with self._connect() as db:
            changed = db.execute("""
                UPDATE objective SET title=?,revision=?,updated_at=?,record=?,sha256=?
                WHERE id=? AND revision=?
            """, self._stored(updated) + (record["revision"],))
            if changed.rowcount != 1:
                raise RevisionConflict("Objective changed during execution. Reload before editing.")
        return updated

    def update(self, id, values, revision):
        with self._connect() as db:
            record = self._read(db, id)
        if type(revision) is not int or revision != record["revision"]:
            raise RevisionConflict("Objective revision changed. Reload before editing.")
        return self._update(record, values)

    def compose(self, title, objective_ids):
        bounded_text(title, MAX_LABEL_BYTES, label=True)
        if (type(objective_ids) not in (list, tuple) or not 2 <= len(objective_ids) <= MAX_NODES // 2
                or any(type(id) is not str for id in objective_ids)
                or len(set(objective_ids)) != len(objective_ids)):
            raise ValueError("choose two or more distinct source Objectives within the node budget")

        sources = []
        program = {"version": 1, "title": title, "fields": [], "outputs": []}
        with self._connect() as db:
            db.execute("BEGIN")
            for index, objective_id in enumerate(objective_ids, 1):
                source = self._read(db, objective_id)
                original = source["program"]
                nodes = original["fields"] + original["outputs"]
                if len(program["fields"]) + len(program["outputs"]) + len(nodes) > MAX_NODES:
                    raise ValueError("composed program exceeds the node budget")
                # The ordinal prefixes stay unique even when source names are 32 bytes long.
                names = {node["id"]: f"s{index}_n{i}_{node['id']}"[:32]
                         for i, node in enumerate(nodes, 1)}
                for field in original["fields"]:
                    name = field["id"]
                    program["fields"].append({**field, "id": names[name],
                                              "default": source["values"][name]})
                for output in original["outputs"]:
                    program["outputs"].append({**output, "id": names[output["id"]],
                                               "args": [names[arg] for arg in output["args"]]})
                sources.append({"id": objective_id, "revision": source["revision"], "title": original["title"],
                                "snapshot_sha256": vektor.digest(source), "nodes": names})
        record = self._new(title, program, {}, sources)
        return self._insert(record, sources)
