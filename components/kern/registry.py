"""Immutable SIS definitions, versioned field state and private literal-input result cache."""

import json

from engine import Graph, check_value
import vektor

MAX_CACHE_ENTRIES = 2048


def install(db):
    db.execute("""CREATE TABLE IF NOT EXISTS capability_version (
        owner TEXT NOT NULL, version INTEGER NOT NULL, created_at TEXT NOT NULL,
        program BLOB NOT NULL, program_sha256 TEXT NOT NULL, dependencies BLOB NOT NULL,
        PRIMARY KEY(owner,version))""")
    db.execute("""CREATE TABLE IF NOT EXISTS capability_state (
        owner TEXT NOT NULL, version INTEGER NOT NULL, inputs BLOB NOT NULL,
        PRIMARY KEY(owner,version))""")
    db.execute("""CREATE TABLE IF NOT EXISTS literal_node_result (
        signature TEXT PRIMARY KEY, value BLOB NOT NULL, checksum TEXT NOT NULL,
        producer TEXT NOT NULL, revision INTEGER NOT NULL)""")


def binding(id, version, program):
    return {"id": id, "version": version, "program_sha256": vektor.digest(program)}


def register(db, record):
    cap = record["capability"]
    if cap != binding(record["id"], cap["version"], record["program"]):
        raise ValueError("capability binding does not match the Objective")
    program = vektor.encode(record["program"])
    provenance = record["provenance"]
    dependencies = vektor.encode({"sources": provenance["sources"], "links": provenance.get("links", [])})
    key = (cap["id"], cap["version"])
    existing = db.execute(
        "SELECT program, dependencies FROM capability_version WHERE owner=? AND version=?", key
    ).fetchone()
    if existing is None:
        db.execute("INSERT INTO capability_version VALUES (?,?,?,?,?,?)",
                   (*key, record["updated_at"], program, cap["program_sha256"], dependencies))
    elif existing != (program, dependencies):
        raise ValueError("an immutable capability version cannot be replaced")
    state = {"values": record["values"],
             "managed_inputs": provenance.get("managed_inputs", {}),
             "maintenance_grants": provenance.get("maintenance_grants", {})}
    db.execute("""INSERT INTO capability_state VALUES (?,?,?)
                  ON CONFLICT(owner,version) DO UPDATE SET inputs=excluded.inputs""",
               (*key, vektor.encode(state)))


def version(db, owner, number):
    found = db.execute("""
        SELECT v.program, v.program_sha256, v.dependencies, s.inputs
        FROM capability_version v JOIN capability_state s USING (owner,version)
        WHERE owner=? AND version=?""", (owner, number)).fetchone()
    if found is None:
        raise ValueError("capability version was not found")
    program, sha, dependencies, inputs = found
    program = json.loads(program)
    if vektor.digest(program) != sha:
        raise ValueError("capability definition checksum mismatch")
    graph = Graph(program)
    state = json.loads(inputs)
    state["values"] = graph.inputs(state["values"])
    return program, json.loads(dependencies), state


def signatures(graph, values):
    # Scalar literal fields have no capability to observe a source or model.
    # Preserve ordered operand identity, exact JSON number representations,
    # evaluator/ABI and derivation structure. Names and UI labels are immaterial.
    keys = {name: vektor.digest(["literal", graph.kinds[name], values[name]]) for name in graph.fields}
    for name in graph.order:
        node = graph.outputs[name]
        keys[name] = vektor.digest(["user-private-literal/v1", vektor.EVALUATOR, node["op"],
                                    graph.kinds[name], [keys[arg] for arg in node["args"]]])
    return {name: keys[name] for name in graph.order}


def lookup_results(db, graph, keys):
    if not keys:
        return {}
    parameters = ",".join("?" for _ in keys)
    rows = db.execute(f"""SELECT signature,value,checksum,producer,revision FROM literal_node_result
                          WHERE signature IN ({parameters})""", tuple(keys.values()))
    by_key = {}
    for key, raw, expected, producer, revision in rows:
        value = json.loads(raw)
        if vektor.digest([key, value, producer, revision]) != expected:
            raise ValueError("shared result checksum mismatch")
        by_key[key] = (value, producer, revision)
    hits = {name: by_key[key] for name, key in keys.items() if key in by_key}
    for name, (value, _, _) in hits.items():
        check_value(graph.kinds[name], value)
    return hits


def publish_results(db, record):
    if record.get("managed_sources"):
        return
    graph = Graph(record["program"])
    keys = signatures(graph, record["values"])
    for name in record["trace"]["recomputed"]:
        value, key = record["results"][name], keys[name]
        producer, revision = record["id"], record["revision"]
        db.execute("INSERT OR IGNORE INTO literal_node_result VALUES (?,?,?,?,?)",
                   (key, vektor.encode(value), vektor.digest([key, value, producer, revision]), producer, revision))
    db.execute("""DELETE FROM literal_node_result WHERE rowid IN
                  (SELECT rowid FROM literal_node_result ORDER BY rowid DESC LIMIT -1 OFFSET ?)""",
               (MAX_CACHE_ENTRIES,))
