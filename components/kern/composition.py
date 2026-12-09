"""Compile a pinned capability composition into one inspectable SIS graph."""

from engine import Graph, MAX_NODES
from vektor import digest


def compile_sources(title, records, links):
    if type(links) is not list or len(links) > MAX_NODES:
        raise ValueError("expected a bounded list of links")
    graphs = {}
    names = {}
    sources = []
    edges = {}
    total = 0
    for index, record in enumerate(records, 1):
        if record.get("managed_sources"):
            raise ValueError("this Objective contains a managed source and cannot be copied to another scope")
        owner = record["id"]
        graph = graphs[owner] = Graph(record["program"])
        nodes = [*graph.fields, *graph.outputs]
        total += len(nodes)
        if total > MAX_NODES + len(links):
            raise ValueError("composed program exceeds the node budget")
        names[owner] = {node: f"s{index}_n{i}_{node}"[:32] for i, node in enumerate(nodes, 1)}
        sources.append({"id": owner, "revision": record["revision"], "title": record["program"]["title"],
                        "snapshot_sha256": digest(record), "capability": record["capability"],
                        "nodes": names[owner]})
        edges[owner] = set()

    bound = set()
    for link in links:
        if (type(link) is not dict or link.keys() != {"from_objective", "output", "to_objective", "field"}
                or any(type(value) is not str for value in link.values())):
            raise ValueError("invalid capability link")
        src, out = link["from_objective"], link["output"]
        dst, target = link["to_objective"], link["field"]
        if (src not in graphs or dst not in graphs or out not in graphs[src].outputs
                or target not in graphs[dst].fields or (dst, target) in bound):
            raise ValueError("link requires an existing output and an unbound target field")
        if not any(target in node["args"] for node in graphs[dst].outputs.values()):
            raise ValueError("the linked field is unused by the receiving capability")
        if graphs[src].kinds[out] != graphs[dst].kinds[target]:
            raise ValueError("capability port types do not match")
        names[dst][target] = names[src][out]
        bound.add((dst, target))
        edges[dst].add(src)

    # Check cycles between definitions even when branches happen to be independent.
    visited = set()

    def visit(owner, path):
        if owner in path:
            raise ValueError("cycle in capability links")
        if owner not in visited:
            for dep in edges[owner]:
                visit(dep, path | {owner})
            visited.add(owner)

    program = {"version": 1, "title": title, "fields": [], "outputs": []}
    for record in records:
        owner = record["id"]
        visit(owner, set())
        graph, remap = graphs[owner], names[owner]
        for name, field in graph.fields.items():
            if (owner, name) not in bound:
                program["fields"].append({**field, "id": remap[name], "default": record["values"][name]})
        for name, node in graph.outputs.items():
            program["outputs"].append({**node, "id": remap[name], "args": [remap[arg] for arg in node["args"]]})
    Graph(program)
    return program, sources
