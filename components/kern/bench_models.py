"""Measure the actual per-request model process and verify defaults and edited semantics."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import tempfile
import time

from engine import evaluate
from models import CATALOG, MODELS, ModelManager
from synthesis import SynthesisError, synthesize

# Independent checks are based on observable values, never specific generated labels/IDs.
# The packing prompt was used while developing the grammar. The other four were held out.
CASES = (
    ("packing", "Build a packing worksheet: 7 crates with 12 mugs per crate. Calculate the total mugs.",
     {7: 9, 12: 11}, [84], [99]),
    ("stock", "For a pottery order I have 18 finished bowls and 7 already reserved. Make a worksheet showing how many bowls are still available.",
     {18: 26, 7: 4}, [11], [22]),
    ("route", "My bicycle route is 48 km and my average speed is 16 km per hour. Show travel time in hours for one way and for a round trip, twice the one-way time.",
     {48: 60, 16: 15}, [3, 6], [4, 8]),
    ("scores", "Make a score checker. Start with home score 9 and away score 6. Show whether the scores match.",
     {9: 6, 6: 6}, [False], [True]),
    ("sign", "Make a sign maker with two editable text fragments defaulting to 'North' and ' Gate'. Join them to produce the sign text.",
     {"North": "East", " Gate": " Lane"}, ["North Gate"], ["East Lane"]),
)


def has_values(actual, expected):
    def equal(left, right):
        if type(right) is bool or type(left) is bool:
            return type(right) is type(left) and right == left
        return left == right

    return all(any(equal(value, target) for value in actual.values()) for target in expected)


def score(program, case):
    _, _, replacements, old, new = case
    edits = {}
    seen = set()
    for field in program["fields"]:
        default = field["default"]
        if type(default) is bool or default not in replacements:
            continue
        if default in seen:
            return {"correct": False, "reason": "Ambiguous or duplicated editable input defaults"}
        seen.add(default)
        edits[field["id"]] = replacements[default]
    initial = evaluate(program, {})
    changed = evaluate(program, edits)
    return {"correct": seen == replacements.keys() and has_values(initial, old) and has_values(changed, new),
            "initial": initial, "edits": edits, "edited_results": changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--candidate", choices=MODELS, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", choices=[c[0] for c in CASES], action="append")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as home:
        manager = ModelManager(home=home, bundled=args.models.resolve(), runtime=args.runtime.resolve())
        manager.select(args.candidate)
        results = {"kind": "real local inference; benchmark evaluator, no persistence or GUI",
                   "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "machine": platform.machine(), "kernel": platform.release(),
                   "cpu": next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                                if line.startswith("model name")), None),
                   "cpu_affinity": sorted(os.sched_getaffinity(0)),
                   "rlimit_as_bytes": resource.getrlimit(resource.RLIMIT_AS),
                   "mem_available_before": next(x for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")),
                   "mem_total": Path("/proc/meminfo").read_text().splitlines()[0],
                   "runtime_tag": CATALOG["runtime"]["tag"],
                   "runtime_sha256": hashlib.sha256(manager.runtime.read_bytes()).hexdigest(),
                   "files_sha256": {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                                    for name in ("bench_models.py", "formula.py", "synthesis.py", "model_runner.py", "models.py",
                                                 "models/catalog.json", "models/sis-v1.gbnf")},
                   "cases": []}
        for case in CASES:
            name, prompt = case[:2]
            if args.case and name not in args.case:
                continue
            row = {"name": name, "held_out": name != "packing", "prompt": prompt, "metrics": {}}
            try:
                row["program"] = synthesize(prompt, manager=manager, metrics=row["metrics"])
                row.update(score(row["program"], case))
            except (SynthesisError, ValueError) as exc:
                row.update(correct=False, error=str(exc))
            results["cases"].append(row)
            args.output.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n")
            print(name, row["correct"], row["metrics"]["total_seconds"], flush=True)


if __name__ == "__main__":
    main()
