"""Version 1 of the KERN semantic instruction set. Values are typed JSON data."""

import math
import operator
import re

MAX_NODES = 64
MAX_LABEL_BYTES = 128
MAX_TEXT_BYTES = 1024
MAX_LIST_ITEMS = 32
KINDS = ("number", "text", "boolean", "number_list")
MAX_INTEGER = (1 << 53) - 1
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,31}")
NUMERIC = {
    "add": operator.add,
    "subtract": operator.sub,
    "multiply": operator.mul,
    "divide": operator.truediv,
    "min": min,
    "max": max,
}
# Every finite binary64 denominator is a power of two. Use its integer
# numerator and the largest denominator to accumulate at most 32 operands.
# This rounds the final float once and allows e.g. mean([1e308, 1e308]).
def _ratio_total(values, divisor):
    ratios = [value.as_integer_ratio() for value in values]
    denominator = max(d for _, d in ratios)
    numerator = sum(n * (denominator // d) for n, d in ratios)
    return numerator / (denominator * divisor)


def _sum(values):
    if all(type(value) is int for value in values):
        return sum(values)
    return _ratio_total(values, 1)


def _mean(values):
    if not values:
        raise ValueError("the mean needs at least one number")
    return _ratio_total(values, len(values))


LIST_OPERATIONS = {
    "sum": _sum,
    "mean": _mean,
    "count": len,
    "scale": lambda values, factor: [value * factor for value in values],
    "filter_at_least": lambda values, floor: [value for value in values if value >= floor],
}
ARITY = {"select": 3, "sum": 1, "mean": 1, "count": 1}
OPERATIONS = {
    **NUMERIC,
    **LIST_OPERATIONS,
    "concat": operator.add,
    "equals": operator.eq,
    "select": lambda condition, yes, no: yes if condition else no,
}


def bounded_text(value, limit, *, label=False):
    if type(value) is not str or len(value) > limit:
        raise ValueError(f"text exceeds its {limit}-byte limit or has the wrong type")
    try:
        size = len(value.encode("utf-8"))
    except UnicodeEncodeError as error:
        raise ValueError("text must be valid Unicode") from error
    if size > limit:
        raise ValueError(f"text exceeds its {limit}-byte limit")
    if label and (not value.strip() or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ValueError("a title or label must contain visible text on one line")


def check_value(kind, value):
    if kind == "text":
        bounded_text(value, MAX_TEXT_BYTES)
    elif kind == "number":
        if type(value) is int and abs(value) <= MAX_INTEGER:
            return
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("numbers must be finite, with integers in the exact 53-bit range")
    elif kind == "number_list":
        if type(value) is not list or len(value) > MAX_LIST_ITEMS:
            raise ValueError(f"expected a list of at most {MAX_LIST_ITEMS} numbers")
        for item in value:
            check_value("number", item)
    elif kind == "boolean":
        if type(value) is not bool:
            raise ValueError("expected a boolean")
    else:
        raise ValueError("unknown field type")


def _keys(obj, expected):
    if type(obj) is not dict or len(obj) != len(expected) or obj.keys() != expected:
        raise ValueError("missing or unexpected keys in semantic program")


def _identifier(name):
    if type(name) is not str or not IDENTIFIER.fullmatch(name):
        raise ValueError("invalid semantic identifier")


def _output_kind(op, args):
    if op in NUMERIC and args == ["number", "number"]:
        return "number"
    if op in ("sum", "mean", "count") and args == ["number_list"]:
        return "number"
    if op in ("scale", "filter_at_least") and args == ["number_list", "number"]:
        return "number_list"
    if op == "concat" and args == ["text", "text"]:
        return "text"
    if op == "equals" and args[0] == args[1]:
        return "boolean"
    if op == "select" and args[0] == "boolean" and args[1] == args[2]:
        return args[1]
    raise ValueError(f"{op} has incompatible operand types")


class Graph:
    """Validated presentation order, evaluation order and types for a single call."""

    def __init__(self, program):
        _keys(program, {"version", "title", "fields", "outputs"})
        if type(program["version"]) is not int or program["version"] != 1:
            raise ValueError("expected semantic program version 1")
        bounded_text(program["title"], MAX_LABEL_BYTES, label=True)
        fields, outputs = program["fields"], program["outputs"]
        if type(fields) is not list or type(outputs) is not list or not fields or not outputs:
            raise ValueError("at least one field and one output are required")
        if len(fields) + len(outputs) > MAX_NODES:
            raise ValueError(f"a semantic program supports at most {MAX_NODES} nodes")

        self.fields = {}
        self.outputs = {}
        self.kinds = {}
        self.order = []
        for field in fields:
            _keys(field, {"id", "label", "kind", "default"})
            name = self._node(field)
            kind = field["kind"]
            if type(kind) is not str or kind not in KINDS:
                raise ValueError("unknown field type")
            check_value(kind, field["default"])
            self.fields[name] = field
            self.kinds[name] = kind
        for output in outputs:
            _keys(output, {"id", "label", "op", "args"})
            name = self._node(output)
            op, args = output["op"], output["args"]
            if type(op) is not str or op not in OPERATIONS:
                raise ValueError("unknown semantic operation")
            if type(args) is not list or len(args) != ARITY.get(op, 2):
                raise ValueError(f"{op} has incorrect arity")
            for arg in args:
                _identifier(arg)
            self.outputs[name] = output

        visiting = set()

        def resolve(name):
            if name in self.kinds:
                return self.kinds[name]
            if name not in self.outputs:
                raise ValueError(f"unknown operand {name}")
            if name in visiting:
                raise ValueError(f"cycle at {name}")
            visiting.add(name)
            node = self.outputs[name]
            kind = _output_kind(node["op"], [resolve(arg) for arg in node["args"]])
            visiting.remove(name)
            self.kinds[name] = kind
            self.order.append(name)
            return kind

        for name in self.outputs:
            resolve(name)

    def _node(self, node):
        name = node["id"]
        _identifier(name)
        bounded_text(node["label"], MAX_LABEL_BYTES, label=True)
        if name in self.fields or name in self.outputs:
            raise ValueError(f"duplicate identifier {name}")
        return name

    def inputs(self, values, *, base=None):
        if type(values) is not dict or len(values) > len(self.fields):
            raise ValueError("expected a map of known input fields")
        if not values.keys() <= self.fields.keys():
            raise ValueError("unrecognized input field")
        snapshot = {}
        for name, field in self.fields.items():
            value = values.get(name, field["default"] if base is None else base[name])
            if type(value) is list and len(value) <= MAX_LIST_ITEMS:
                # The caller may edit its list while the isolated worker runs.
                value = value.copy()
            check_value(self.kinds[name], value)
            snapshot[name] = value
        return snapshot

    def check_results(self, results):
        if type(results) is not dict or results.keys() != self.outputs.keys():
            raise ValueError("execution result does not match the program")
        for name, value in results.items():
            check_value(self.kinds[name], value)


def validate(program):
    """Check the closed schema, bounds, DAG and type rules. Preserve declaration order."""
    Graph(program)
    return program


def evaluate(program, values):
    """Pure worker entry point. Missing fields take their declared defaults."""
    graph = Graph(program)
    memo = graph.inputs(values)
    for name in graph.order:
        node = graph.outputs[name]
        args = [memo[arg] for arg in node["args"]]
        try:
            value = OPERATIONS[node["op"]](*args)
        except ArithmeticError as error:
            raise ValueError(f"arithmetic failed at {name}: {error}") from error
        check_value(graph.kinds[name], value)
        memo[name] = value
    return {name: memo[name] for name in graph.outputs}


def additions(program, patch):
    """Compile a proposed append-only change. Existing declarations cannot be replaced."""
    validate(program)
    _keys(patch, {"fields", "outputs"})
    fields, outputs = patch["fields"], patch["outputs"]
    if type(fields) is not list or type(outputs) is not list or not outputs:
        raise ValueError("an extension requires a fields list and at least one new output")
    if len(fields) + len(outputs) + len(program["fields"]) + len(program["outputs"]) > MAX_NODES:
        raise ValueError("extended program exceeds the node budget")
    return validate({**program, "fields": program["fields"] + fields,
                     "outputs": program["outputs"] + outputs})
