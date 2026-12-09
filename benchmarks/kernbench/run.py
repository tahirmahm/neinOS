#!/usr/bin/env python3
"""Replay acquired SIS programs through four deterministic, persisted transfer strategies."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "components/verification/kern/evidence/formula-host"
STRATEGIES = ("separate", "workflow", "fused_workflow", "kern")
TITLE = "Print an exhibition copy of every page in a weekly thesis reading plan"


def port(program, group, label):
    matches = [node["id"] for node in program[group] if node["label"] == label]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one {label!r} in {group}")
    return matches[0]


def corpus(seed):
    rng = random.Random(seed)
    old = [5, 28, 7]
    examples = []
    for _ in range(3):
        for kind, changed in (("upstream", [0]), ("downstream", [2]), ("both", [1, 2]),
                              ("unchanged", []), ("new", [0, 1, 2]), ("revisit", [])):
            values = list(old)
            if kind == "revisit":
                values = list(examples[rng.randrange(len(examples))][1])
            for i in changed:
                maximum = (14, 80, 38)[i]
                values[i] = rng.choice([n for n in range(maximum + 1) if n != old[i]])
            examples.append((kind, values))
            old = values
    return examples


class IndependentApps:
    """Two standalone generated applications. An external adapter explicitly transfers the result."""
    def __init__(self, path):
        from store import Store
        self.store = Store(path)

    def prepare(self, acquired):
        first, second = acquired["sources"]
        reading = self.store.create(first["prompt"], first["program"])
        fees = self.store.create(second["prompt"], second["program"])
        correct = port(fees["program"], "fields", "Price per sheet")
        fees = self.store.update(fees["id"], {correct: acquired["price"]}, fees["revision"])
        self.records = [reading, fees]
        return [r["id"] for r in self.records]

    def reopen(self, identifiers):
        self.records = [self.store.get(identifier) for identifier in identifiers]
        return self.answers()

    def answers(self):
        return [r["results"][port(r["program"], "outputs", label)] for r, label in
                zip(self.records, ("Weekly pages", "Printing budget"))]

    def change(self, values):
        days, rate, price = values
        for index, labeled in enumerate(({"Days": days, "Pages per day": rate},
                                         {"Price per sheet": price})):
            current = self.records[index]
            if index:
                labeled["Sheets"] = self.answers()[0]
            patch = {port(current["program"], "fields", key): v for key, v in labeled.items()}
            if any(current["values"][key] != v for key, v in patch.items()):
                self.records[index] = self.store.update(current["id"], patch, current["revision"])
        return self.answers()


class LinkedObjective(IndependentApps):
    def prepare(self, acquired):
        source_ids = super().prepare(acquired)
        first, second = self.records
        link = {"from_objective": first["id"], "output": port(first["program"], "outputs", "Weekly pages"),
                "to_objective": second["id"], "field": port(second["program"], "fields", "Sheets")}
        self.linked = self.store.compose(TITLE, source_ids, [link])
        return self.linked["id"]

    def reopen(self, identifier):
        self.linked = self.store.get(identifier)
        return self.answers()

    def answers(self):
        r = self.linked
        return [r["results"][port(r["program"], "outputs", label)] for label in ("Weekly pages", "Printing budget")]

    def change(self, values):
        r = self.linked
        fields = ("Days", "Pages per day", "Price per sheet")
        patch = {port(r["program"], "fields", label): v for label, v in zip(fields, values)}
        if any(r["values"][key] != v for key, v in patch.items()):
            self.linked = self.store.update(r["id"], patch, r["revision"])
        return self.answers()


class ParameterizedWorkflow:
    """A two-stage executable library with SQLite persistence, output wiring and exact memoization."""
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS definitions(name PRIMARY KEY, program TEXT, digest TEXT)")
        self.db.execute("CREATE TABLE IF NOT EXISTS memo(digest TEXT, inputs TEXT, outputs TEXT, PRIMARY KEY(digest, inputs))")
        self.db.execute("CREATE TABLE IF NOT EXISTS latest(id PRIMARY KEY, state TEXT)")

    def prepare(self, acquired):
        from engine import Graph
        self.defs = {}
        for name, src in zip(("read", "price"), acquired["sources"]):
            program = src["program"]
            Graph(program)
            data = json.dumps(program, sort_keys=True)
            digest = hashlib.sha256(data.encode()).hexdigest()
            self.db.execute("INSERT INTO definitions VALUES(?,?,?)", (name, data, digest))
            self.defs[name] = (program, digest)
        self.latest = None
        self.db.commit()
        return 1

    def reopen(self, identifier):
        self.defs = {name: (json.loads(program), digest) for name, program, digest in
                     self.db.execute("SELECT name,program,digest FROM definitions")}
        (state,) = self.db.execute("SELECT state FROM latest WHERE id=?", (identifier,)).fetchone()
        self.latest = json.loads(state)
        return self.latest["outputs"]

    def call(self, name, labeled, output):
        from sandbox import run
        program, digest = self.defs[name]
        inputs = {port(program, "fields", k): v for k, v in labeled.items()}
        key = json.dumps(inputs, sort_keys=True)
        hit = self.db.execute("SELECT outputs FROM memo WHERE digest=? AND inputs=?", (digest, key)).fetchone()
        if hit:
            outputs = json.loads(hit[0])
        else:
            outputs = run(program, inputs)
            self.db.execute("INSERT INTO memo VALUES(?,?,?)", (digest, key, json.dumps(outputs)))
        return outputs[port(program, "outputs", output)]

    def change(self, values):
        if self.latest and self.latest["inputs"] == values:
            return self.latest["outputs"]
        days, rate, price = values
        with self.db:
            weekly = self.call("read", {"Days": days, "Pages per day": rate}, "Weekly pages")
            cost = self.call("price", {"Sheets": weekly, "Price per sheet": price}, "Printing budget")
            self.latest = {"inputs": values, "outputs": [weekly, cost]}
            self.db.execute("INSERT OR REPLACE INTO latest VALUES(1,?)", (json.dumps(self.latest),))
        return [weekly, cost]


class FusedWorkflow(ParameterizedWorkflow):
    """Reusable workflow with an ahead-of-time linked graph, incremental evaluation and exact snapshots."""
    def prepare(self, acquired):
        from composition import compile_sources
        from engine import Graph

        super().prepare(acquired)
        sources = []
        for name in ("read", "price"):
            program, digest = self.defs[name]
            values = Graph(program).inputs({})
            if name == "price":
                values[port(program, "fields", "Price per sheet")] = acquired["price"]
            sources.append({"id": name, "program": program, "values": values, "revision": 1,
                            "capability": {"id": name, "version": 1, "program_sha256": digest}})
        link = {"from_objective": "read", "output": port(sources[0]["program"], "outputs", "Weekly pages"),
                "to_objective": "price", "field": port(sources[1]["program"], "fields", "Sheets")}
        self.program, _ = compile_sources(TITLE, sources, [link])
        data = json.dumps(self.program, sort_keys=True)
        self.digest = hashlib.sha256(data.encode()).hexdigest()
        self.db.execute("INSERT INTO definitions VALUES('fused',?,?)", (data, self.digest))
        self.db.commit()
        return 1

    def reopen(self, identifier):
        result = super().reopen(identifier)
        self.program, self.digest = self.defs["fused"]
        return result

    def change(self, values):
        from vektor import EVALUATOR, execute

        if self.latest and self.latest["inputs"] == values:
            return self.latest["outputs"]
        key = json.dumps(values)
        revision = self.latest["revision"] + 1 if self.latest else 1
        with self.db:
            row = self.db.execute("SELECT outputs FROM memo WHERE digest=? AND inputs=?", (self.digest, key)).fetchone()
            if row:
                snapshot = json.loads(row[0])
            else:
                mapped = {port(self.program, "fields", label): value for label, value in
                          zip(("Days", "Pages per day", "Price per sheet"), values)}
                previous = self.latest["snapshot"] if self.latest else None
                results, stamps, _ = execute(self.program, mapped, revision, previous)
                snapshot = {"values": mapped, "results": results, "evaluator": EVALUATOR, "provenance": {"nodes": stamps}}
                self.db.execute("INSERT INTO memo VALUES(?,?,?)", (self.digest, key, json.dumps(snapshot)))
            answers = [snapshot["results"][port(self.program, "outputs", label)] for label in ("Weekly pages", "Printing budget")]
            self.latest = {"inputs": values, "outputs": answers, "revision": revision, "snapshot": snapshot}
            self.db.execute("INSERT OR REPLACE INTO latest VALUES(1,?)", (json.dumps(self.latest),))
        return answers


def worker(spec):
    sys.path.insert(0, spec["runtime"])
    runtime = Path(spec["runtime"]).resolve()
    calls = []
    def audit(event, args):
        if event == "subprocess.Popen":
            if args[1] != ["/usr/bin/python3", "-I", "-B", "-S", str(runtime / "_kern_worker.py")]:
                raise RuntimeError("only the SIS evaluator may run during deterministic replay")
            calls.append(1)
        if event in {"socket.connect", "socket.bind"} or (event == "import" and args[0] in {"synthesis", "models", "model_runner"}):
            raise RuntimeError("model and network access excluded from deterministic replay")
    sys.addaudithook(audit)
    impl = {"separate": IndependentApps, "workflow": ParameterizedWorkflow,
            "fused_workflow": FusedWorkflow, "kern": LinkedObjective}[spec["strategy"]]
    runner = impl(Path(spec["dir"]) / "state.db")
    if spec["phase"] == "prepare":
        identifier = runner.prepare(json.loads((EVIDENCE / "transfer/acquired.json").read_text()))
        result = runner.change([5, 28, 7])
        print(json.dumps({"id": identifier, "actual": result, "calls": len(calls)}))
        return
    initial = runner.reopen(spec["id"])
    print(json.dumps({"actual": initial, "calls": len(calls)}), flush=True)
    for kind, values in corpus(spec["seed"]):
        before = len(calls)
        start = time.perf_counter_ns()
        actual = runner.change(values)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        expected = [values[0] * values[1], math.prod(values)]
        print(json.dumps({"kind": kind, "inputs": values, "expected": expected, "actual": actual,
                          "pass": actual == expected, "ms": round(elapsed, 4), "calls": len(calls) - before}))


def describe(values):
    return {"median": round(statistics.median(values), 3),
            "p95_nearest_rank": round(sorted(values)[math.ceil(.95 * len(values)) - 1], 3)}


def run(args):
    if args.repetitions < 1:
        raise ValueError("use at least one repetition")
    observed = []
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "--worker"]
    for repetition in range(args.repetitions):
        seed = args.seed + repetition
        order = list(STRATEGIES)
        random.Random(seed).shuffle(order)
        for strategy in order:
            with tempfile.TemporaryDirectory() as tmp:
                spec = {"strategy": strategy, "runtime": str(args.runtime.resolve()), "seed": seed,
                        "dir": tmp, "phase": "prepare"}
                start = time.perf_counter_ns()
                init = json.loads(subprocess.check_output(command, input=json.dumps(spec), text=True))
                setup = (time.perf_counter_ns() - start) / 1e6
                spec.update(phase="reopen", id=init["id"])
                start = time.perf_counter_ns()
                with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
                    proc.stdin.write(json.dumps(spec))
                    proc.stdin.close()
                    first = json.loads(proc.stdout.readline())
                    cold = (time.perf_counter_ns() - start) / 1e6
                    edits = [json.loads(line) for line in proc.stdout]
                    if proc.wait():
                        raise RuntimeError("benchmark subprocess failed")
                passed = init["actual"] == first["actual"] == [140, 980] and first["calls"] == 0
                passed = passed and len(edits) == len(corpus(seed)) and all(e["pass"] for e in edits)
                observed.append({"strategy": strategy, "seed": seed, "setup_ms": round(setup, 3),
                                 "cold_reopen_ms": round(cold, 3), "prepare": init, "reopen": first,
                                 "edits": edits, "passed": passed})
    summaries = {}
    for strategy in STRATEGIES:
        trials = [r for r in observed if r["strategy"] == strategy]
        edits = [e for r in trials for e in r["edits"]]
        summaries[strategy] = {"passed_edits": sum(e["pass"] for e in edits), "edits": len(edits),
                               "worker_launches_during_edits": sum(e["calls"] for e in edits),
                               "setup_ms": describe([r["setup_ms"] for r in trials]),
                               "process_cold_reopen_ms": describe([r["cold_reopen_ms"] for r in trials]),
                               "edit_ms": describe([e["ms"] for e in edits])}
    files = ("engine.py", "store.py", "registry.py", "vektor.py", "sandbox.py", "_kern_worker.py", "composition.py")
    report = {"architecture": platform.machine(), "python": platform.python_version(),
              "cpu": next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                           if s.startswith("model name")), None),
              "cpu_quota": Path("/sys/fs/cgroup/cpu.max").read_text().strip(),
              "inputs_sha256": hashlib.sha256((EVIDENCE / "transfer/acquired.json").read_bytes()).hexdigest(),
              "runtime_sha256": {name: hashlib.sha256((args.runtime / name).read_bytes()).hexdigest() for name in files},
              "summary": summaries, "runs": observed}
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(json.dumps(summaries, indent=2))
    return int(not all(row["passed"] for row in observed))


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker(json.load(sys.stdin))
    else:
        ap = argparse.ArgumentParser(description=__doc__)
        ap.add_argument("--runtime", type=Path, default=ROOT / "components/kern")
        ap.add_argument("--seed", type=int, default=173204)
        ap.add_argument("--repetitions", type=int, default=5)
        ap.add_argument("--output", type=Path, required=True, help="new result path")
        raise SystemExit(run(ap.parse_args()))
