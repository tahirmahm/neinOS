"""Private saved workflow and Live Project metadata owned by the desktop user."""

import json
import os
import sqlite3
import stat
import uuid
from pathlib import Path


RUNNING = {"queued", "running", "cancelling", "awaiting_approval", "committing"}
STATES = {
    "queued": "Waiting to run", "running": "Running", "cancelling": "Cancelling",
    "cancelled": "Cancelled", "succeeded": "Completed", "failed": "Failed",
    "awaiting_approval": "Ready for review", "committing": "Saving output",
    "interrupted": "Interrupted", "commit_uncertain": "Check the destination",
}


def clean_text(value, limit, message, *, multiline=False):
    value = value.strip()
    if not value or len(value.encode("utf-8")) > limit or any(
        ord(char) < 32 and (not multiline or char not in "\n\t") or ord(char) == 127
        for char in value
    ):
        raise ValueError(message)
    return value


def step_specs(items):
    if not 1 <= len(items) <= 16:
        raise ValueError("Add between one and sixteen steps.")
    steps = []
    for item in items:
        if item.get("kind") == "check":
            steps.append({"kind": "check"})
        elif item.get("kind") == "search":
            limit = item.get("limit")
            if type(limit) is not int or not 1 <= limit <= 20:
                raise ValueError("Choose between 1 and 20 matches for each search.")
            query = clean_text(item.get("query", ""), 512, "Enter words to find in each search step.")
            steps.append({"kind": "search", "query": query, "limit": limit})
        else:
            raise ValueError("Choose a supported action.")
    return steps


def task_steps(items):
    return [
        {"method": "system.ping", "params": {}}
        if step["kind"] == "check"
        else {"method": "memory.search", "params": {"query": step["query"], "limit": step["limit"]}}
        for step in step_specs(items)
    ]


def report_name(value):
    plain = clean_text(value, 224, "Enter a short report filename.")
    if any(char in plain for char in "/\\") or plain.startswith("."):
        raise ValueError("Choose a visible filename inside the project folder.")
    if not plain.endswith((".txt", ".md")):
        plain += ".txt"
    return plain


def source_name(value):
    import re

    name = value.strip()
    if len(name) > 160 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.(txt|md|csv)", name):
        raise ValueError("Use a project filename such as brief.txt or amounts.txt, without spaces.")
    return name


def project_intent(project):
    def node(identifier, dependencies, kind, **arguments):
        return {
            "id": identifier, "dependencies": dependencies,
            "operation": {"type": kind, **arguments},
        }

    return {
        "id": project["id"], "scope": "configured-project",
        "objective": project["name"],
        "constraints": ["Keep the input files intact and save the report as a new file."],
        "authorized_sources": [project["brief"], project["amounts"]],
        "required_capabilities": ["source.read", "artifact.create"], "update_triggers": [],
        "budget": {
            "max_model_calls": 0, "max_model_input_bytes": 4096,
            "max_model_output_bytes": 4096, "max_run_ms": 15000,
        },
        "nodes": [
            node("brief", [], "source", name=project["brief"], allow_missing=False),
            node("summary", ["brief"], "normalize_whitespace"),
            node("amounts", [], "source", name=project["amounts"], allow_missing=False),
            node("total", ["amounts"], "sum_integers"),
            node("combine", ["summary", "total"], "concat", separator="\n\nTotal: "),
            node("report", ["combine"], "artifact"),
        ],
    }


class Library:
    def __init__(self):
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        if not base.is_absolute():
            raise OSError("Expected an absolute local data directory")
        folder = base / "neinos-workflows"
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        details = folder.lstat()
        if not stat.S_ISDIR(details.st_mode) or details.st_uid != os.getuid() or details.st_mode & 0o077:
            raise OSError("Expected a private workflow directory")
        path = folder / "library.db"
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            details = os.fstat(descriptor)
            if not stat.S_ISREG(details.st_mode) or details.st_uid != os.getuid() or details.st_mode & 0o077:
                raise OSError("Expected a private workflow database")
        finally:
            os.close(descriptor)
        self.connection = sqlite3.connect(path, timeout=0.25)
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS workflows (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, definition TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT, workflow_id TEXT NOT NULL,
                remote_id TEXT NOT NULL, engine TEXT NOT NULL, state TEXT NOT NULL,
                definition TEXT NOT NULL, started TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                FOREIGN KEY(workflow_id) REFERENCES workflows(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS workflow_runs ON runs(workflow_id, id DESC);
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, brief TEXT NOT NULL,
                amounts TEXT NOT NULL, registered INTEGER NOT NULL DEFAULT 0
            );
        """)

    def workflows(self):
        return [{"id": key, "name": name} | json.loads(definition)
                for key, name, definition in self.connection.execute(
                    "SELECT id, name, definition FROM workflows ORDER BY name COLLATE NOCASE, id"
                )]

    def save(self, key, name, definition):
        if not key:
            key = uuid.uuid4().hex
        with self.connection:
            self.connection.execute(
                "INSERT INTO workflows VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET "
                "name = excluded.name, definition = excluded.definition",
                (key, name, json.dumps(definition)),
            )
        return key

    def delete(self, key):
        with self.connection:
            active = self.connection.execute("SELECT state FROM runs WHERE workflow_id = ?", (key,))
            if any(state in RUNNING for state, in active):
                raise ValueError("Finish or cancel the active runs before removing this workflow.")
            self.connection.execute("DELETE FROM workflows WHERE id = ?", (key,))

    def runs(self, key):
        return [
            {"key": str(identifier), "remote": int(remote), "engine": engine, "state": state,
             "started": started, "definition": json.loads(definition)}
            for identifier, remote, engine, state, started, definition in self.connection.execute(
                "SELECT id, remote_id, engine, state, started, definition FROM runs "
                "WHERE workflow_id = ? ORDER BY id DESC LIMIT 25", (key,)
            )
        ]

    def record_run(self, key, remote, engine, state, definition):
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO runs (workflow_id, remote_id, engine, state, definition) VALUES (?, ?, ?, ?, ?)",
                (key, str(remote), engine, state, json.dumps(definition)),
            )
        return str(cursor.lastrowid)

    def change_state(self, key, state):
        with self.connection:
            self.connection.execute("UPDATE runs SET state = ? WHERE id = ?", (state, key))

    def projects(self):
        return [
            {"id": key, "name": name, "brief": brief, "amounts": amounts, "registered": bool(registered)}
            for key, name, brief, amounts, registered in self.connection.execute(
                "SELECT id, name, brief, amounts, registered FROM projects ORDER BY name COLLATE NOCASE, id"
            )
        ]

    def create_project(self, name, brief, amounts):
        key = f"project-{uuid.uuid4().hex}"
        with self.connection:
            self.connection.execute(
                "INSERT INTO projects (id, name, brief, amounts) VALUES (?, ?, ?, ?)",
                (key, name, brief, amounts),
            )
        return key

    def register_project(self, key):
        with self.connection:
            self.connection.execute("UPDATE projects SET registered = 1 WHERE id = ?", (key,))
