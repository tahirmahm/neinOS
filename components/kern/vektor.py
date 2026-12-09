"""Schedule the affected SIS subgraph. Preserve Delta's conservative invalidation rule."""

import hashlib
import json

from engine import Graph

# Bump when evaluation semantics change. A cache entry from another evaluator is cold.
EVALUATOR = "vektor-sis1/1"


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def _repair_program(program, graph, dirty, boundary):
    # A clean predecessor becomes a typed input at the boundary of the repair.
    # No extra graph instructions or access to the persisted store in the child.
    neutral = {"number": 0, "text": "", "boolean": False}
    return {
        "title": program["title"],
        "version": program["version"],
        "fields": [{"id": name, "label": name, "kind": graph.kinds[name],
                    "default": neutral[graph.kinds[name]]} for name in boundary],
        "outputs": [node for name, node in graph.outputs.items() if name in dirty],
    }


def execute(program, values, revision, previous=None):
    """Return one complete new snapshot, or raise without altering its predecessor."""
    import sandbox

    graph = Graph(program)
    values = graph.inputs(values)
    cold = previous is None or previous["evaluator"] != EVALUATOR
    changed = [name for name in values
               if cold or encode(values[name]) != encode(previous["values"][name])]
    affected = set(changed)
    dirty = []
    reused = []
    for name in graph.order:
        if cold or any(arg in affected for arg in graph.outputs[name]["args"]):
            affected.add(name)
            dirty.append(name)
        else:
            reused.append(name)

    results = {name: previous["results"][name] for name in reused}
    if dirty:
        if len(dirty) == len(graph.outputs):
            partial = sandbox.run(program, values)
            graph.check_results(partial)
        else:
            dirty_set = set(dirty)
            boundary = sorted({arg for name in dirty for arg in graph.outputs[name]["args"]
                               if arg not in dirty_set})
            inputs = {**results, **values}
            subset = _repair_program(program, graph, dirty_set, boundary)
            partial = sandbox.run(subset, {name: inputs[name] for name in boundary})
            Graph(subset).check_results(partial)
        results.update(partial)
    graph.check_results(results)

    # Each stamp binds an output, its rule and all ordered predecessor stamps.
    # A changed upstream observation propagates even when its numeric result is equal.
    stamps = {}
    for name in graph.fields:
        if name not in affected:
            stamps[name] = previous["provenance"]["nodes"][name]
            continue
        value_hash = digest(values[name])
        stamps[name] = {
            "dependencies": [], "evaluated_revision": revision, "value_sha256": value_hash,
            "validity_sha256": digest([EVALUATOR, graph.fields[name], value_hash]),
        }
    for name in graph.order:
        if name not in affected:
            stamps[name] = previous["provenance"]["nodes"][name]
            continue
        rule = graph.outputs[name]
        parents = [stamps[arg]["validity_sha256"] for arg in rule["args"]]
        value_hash = digest(results[name])
        stamps[name] = {
            "dependencies": rule["args"], "evaluated_revision": revision, "value_sha256": value_hash,
            "validity_sha256": digest([EVALUATOR, rule, parents, value_hash]),
        }
    trace = {"changed_fields": changed, "recomputed": dirty, "reused": reused}
    return results, stamps, trace
