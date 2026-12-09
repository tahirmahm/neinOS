"""Score anonymised programs against preregistered default and edit points."""
import json
from pathlib import Path
import re
import sys

from engine import evaluate

directory = Path(sys.argv[1])
oracle = {c["id"]: c for c in json.loads((directory / "oracle.json").read_text())["cases"]}

extra = directory / "oracle-extra.json"
if extra.is_file():
    oracle.update({c["id"]: c for c in json.loads(extra.read_text())["cases"]})

def equal(a, b):
    if type(a) is bool or type(b) is bool:
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-8 * max(1, abs(b))
    if type(a) is list and type(b) is list:
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b

def normalized(text):
    return " ".join(re.findall(r"\w+", text.casefold()))

def bind(names, ports, defaults=None):
    if len(ports) != len(names):
        raise ValueError(f"expected {len(names)} ports, got {len(ports)}")
    chosen = [None] * len(names)
    available = list(ports)
    for i, name in enumerate(names):
        matches = [p for p in available if normalized(p["label"]) == normalized(name)]
        if len(matches) == 1:
            chosen[i] = matches[0]
            available.remove(matches[0])
    if defaults is not None:
        for i, default in enumerate(defaults):
            if chosen[i] is not None:
                continue
            matches = [p for p in available if equal(p["default"], default)]
            if len(matches) == 1:
                chosen[i] = matches[0]
                available.remove(matches[0])
    # Remaining ports are in the candidate's declared order, independent of calculations.
    it = iter(available)
    return [p if p is not None else next(it) for p in chosen]

def grade(case, row):
    scored = {"case": row["case"], "alias": row["alias"], "program_returned": "program" in row,
              "semantic_pass": False, "exact_labels_pass": False, "scenarios": []}
    if "program" not in row:
        scored["error"] = row["error"]
        return scored
    prog = row["program"]
    # Fixed scalar operands and the compiler's internal steps are not requested model ports.
    fields = [p for p in prog["fields"] if not p["id"].startswith("constant_")]
    outputs = [p for p in prog["outputs"] if not p["id"].startswith("step_")]
    first = case["points"][0]
    try:
        fields = bind(case["fields"], fields, first["inputs"])
        outputs = bind(case["outputs"], outputs)
        scored["defaults_ok"] = all(equal(p["default"], v) for p, v in zip(fields, first["inputs"]))
        scored["labels_ok"] = [p["label"] for p in fields + outputs] == case["fields"] + case["outputs"]
        for index, pt in enumerate(case["points"]):
            edits = {} if index == 0 else {p["id"]: v for p, v in zip(fields, pt["inputs"])}
            actual = evaluate(prog, edits)
            values = [actual[p["id"]] for p in outputs]
            scored["scenarios"].append({"actual": values, "expected": pt["expected"], "pass": equal(values, pt["expected"])})
        scored["semantic_pass"] = scored["defaults_ok"] and all(p["pass"] for p in scored["scenarios"])
        scored["exact_labels_pass"] = scored["semantic_pass"] and scored["labels_ok"]
    except Exception as exc:
        scored["error"] = str(exc)
    return scored

rows = [grade(oracle[r["case"]], r) for r in map(json.loads, (directory / "anonymous.jsonl").read_text().splitlines())]
(directory / "blind-scores.json").write_text(json.dumps(rows, indent=2) + "\n")
