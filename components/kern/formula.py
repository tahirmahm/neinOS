"""Lower bounded worksheet expressions into canonical typed SIS v1. Never execute source text."""

import ast
from collections import Counter

from engine import ARITY, LIST_OPERATIONS, MAX_NODES, additions, validate


BINARY = {ast.Add: "add", ast.Sub: "subtract", ast.Mult: "multiply", ast.Div: "divide"}
FUNCTIONS = {"min": 2, "max": 2, "concat": 2, "equals": 2, "select": 3,
             "add": 2, "subtract": 2, "multiply": 2, "divide": 2,
             **{name: ARITY.get(name, 2) for name in LIST_OPERATIONS}}


def lower(candidate, base=None, *, collections=True):
    """Compile the proposed definitions, validate with the runtime, and return just the additions for a patch."""
    keys = {"fields", "outputs"} if base is not None else {"version", "title", "fields", "outputs"}
    if type(candidate) is not dict or set(candidate) != keys:
        raise ValueError("unexpected worksheet source keys")
    fields, formulas = candidate["fields"], candidate["outputs"]
    if (type(fields) is not list or type(formulas) is not list or not formulas
            or len(fields) + len(formulas) > MAX_NODES):
        raise ValueError("expected editable fields and at least one result")
    if not collections and any(type(field) is dict and field.get("kind") == "number_list" for field in fields):
        raise ValueError("numeric collections require a number-list worksheet")
    original = base or {"fields": [], "outputs": []}
    reserved = set()
    for node in [*original["fields"], *original["outputs"], *fields, *formulas]:
        if type(node) is not dict or "id" not in node:
            raise ValueError("a port must have an identifier")
        name = node["id"]
        if type(name) is not str or name in reserved:
            raise ValueError("each port needs a unique identifier")
        reserved.add(name)
    outputs, literal_fields = [], []
    counters = Counter()
    literals = {}
    available = {node["id"] for node in [*original["fields"], *original["outputs"], *fields]}

    def fresh(prefix):
        while True:
            counters[prefix] += 1
            name = f"{prefix}_{counters[prefix]}"
            if name not in reserved:
                reserved.add(name)
                return name

    def operand(node, label, destination=None):
        if isinstance(node, ast.Name):
            if node.id not in available:
                raise ValueError(f"{node.id} does not name a declared input or preceding output")
            if destination:
                raise ValueError("a calculated result needs an operation on its inputs")
            return node.id
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant) and type(node.operand.value) in (float, int):
            node = ast.Constant(-node.operand.value)
        if isinstance(node, ast.Constant) and type(node.value) in (float, int):
            if destination:
                raise ValueError("a constant is not an interactive result")
            if node.value not in literals:
                name = fresh("constant")
                literal_fields.append({"id": name, "label": f"Constant {node.value}", "kind": "number", "default": node.value})
                literals[node.value] = name
            return literals[node.value]
        if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
            operation, args = BINARY[type(node.op)], [node.left, node.right]
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.Eq):
            operation, args = "equals", [node.left, node.comparators[0]]
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS
                and not node.keywords and len(node.args) == FUNCTIONS[node.func.id]):
            operation, args = node.func.id, node.args
        else:
            raise ValueError("the formula contains an unsupported expression or function arity")
        if not collections and operation in LIST_OPERATIONS:
            raise ValueError("numeric collection operations require a number-list worksheet")
        refs = [operand(arg, label) for arg in args]
        name = destination or fresh("step")
        outputs.append({"id": name, "label": label if destination else f"{label} · step {counters['step']}",
                        "op": operation, "args": refs})
        available.add(name)
        return name

    for result in formulas:
        if set(result) != {"id", "label", "formula"}:
            raise ValueError("invalid calculated result")
        expr = result["formula"]
        if type(expr) is not str or not expr or len(expr) > 512:
            raise ValueError("the formula is missing or too long")
        try:
            tree = ast.parse(expr.strip(), mode="eval").body
        except (SyntaxError, RecursionError, ValueError):
            raise ValueError("invalid formula syntax") from None
        nodes = list(ast.walk(tree))
        if len(nodes) > 128 or not any(isinstance(n, ast.Name) and n.id in available for n in nodes):
            raise ValueError("a bounded calculation must depend on a declared input or output")
        operand(tree, result["label"], result["id"])
    patch = {"fields": fields + literal_fields, "outputs": outputs}
    if base is not None:
        additions(base, patch)
        return patch
    return validate({**candidate, **patch})
