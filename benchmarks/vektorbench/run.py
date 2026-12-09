#!/usr/bin/env python3
"""Measure bounded deterministic Objective execution with matched cache and queue policies."""

import argparse
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import random
import resource
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "components" / "kern"
sys.path.insert(0, str(RUNTIME))

import registry
import sandbox
from store import Store
import vektor

SEEDS = (977, 1439, 2039)
# Definitions are (use previous Objective graph, use persistent exact cache, order).
POLICIES = {
    "full_fifo": (False, False, "fifo"),
    "exact_fifo": (False, True, "fifo"),
    "incremental_fifo": (True, False, "fifo"),
    "combined_fifo": (True, True, "fifo"),
    "full_edf": (False, False, "edf"),
    "combined_edf": (True, True, "edf"),
}
PORTS = ("units", "rate", "hours", "wage", "base", "fee")
DEADLINES_MS = (45, 100, 180, 350)


def make_program(client, values):
    ops = [("stock", "multiply", "units", "rate"), ("labour", "multiply", "hours", "wage"),
           ("fixed", "add", "base", "fee"), ("variable", "add", "stock", "labour"),
           ("total", "add", "variable", "fixed"), ("peak", "max", "stock", "labour")]
    return {"version": 1, "title": f"Production estimate {client}",
            "fields": [{"id": name, "label": name.capitalize(), "kind": "number", "default": values[name]}
                       for name in PORTS],
            "outputs": [{"id": name, "label": name.capitalize(), "op": op, "args": [a, b]}
                        for name, op, a, b in ops]}


def reference(values):
    stock = values["units"] * values["rate"]
    labour = values["hours"] * values["wage"]
    fixed = values["base"] + values["fee"]
    return {"stock": stock, "labour": labour, "fixed": fixed, "variable": stock + labour,
            "total": stock + labour + fixed, "peak": max(stock, labour)}


def workload(seed, overlap):
    rng = random.Random(seed)
    base = {name: rng.randint(2, 19) + i * 31 for i, name in enumerate(PORTS)}
    edits = (rng.randint(2, 10), rng.randint(2, 10))
    states = []
    for client in range(4):
        offset = 0 if overlap else 1000 * client
        values = {name: value + offset for name, value in base.items()}
        if overlap and client == 3:
            values["fee"] += 1
        states.append(values)
    batches = []
    for revision in range(1, 4):
        deadlines = list(DEADLINES_MS)
        rng.shuffle(deadlines)
        batch = []
        for client, values in enumerate(states):
            if revision == 2:
                values["units"] += edits[0]
            if revision == 3:
                values["hours"] += edits[1]
            batch.append({"client": client, "revision": revision, "deadline_ms": deadlines[client],
                          "values": values.copy()})
        batches.append(batch)
    return batches


@contextmanager
def execution_policy(incremental, exact, counter):
    # These process-local wrappers alter only the two existing reuse inputs
    # and cache-write ablation. Every calculated value uses the real worker.
    original_execute = vektor.execute
    original_run = sandbox.run
    original_popen = subprocess.Popen

    def execute(program, values, revision, previous=None, **options):
        if not exact:
            options["lookup"] = None
        return original_execute(program, values, revision, previous if incremental else None, **options)

    def evaluate(program, values):
        counter["nodes"] += len(program["outputs"])
        return original_run(program, values)

    def launch(args, *rest, **kwargs):
        proc = original_popen(args, *rest, **kwargs)
        if args[-1] != str(sandbox._WORKER):
            raise RuntimeError("unexpected child during a measured dispatch")
        counter["workers"] += 1
        return proc

    with ExitStack() as stack:
        stack.enter_context(patch.object(vektor, "execute", execute))
        if not exact:
            stack.enter_context(patch.object(registry, "publish_results", lambda db, record: None))
        stack.enter_context(patch.object(sandbox, "run", evaluate))
        stack.enter_context(patch.object(subprocess, "Popen", launch))
        yield


def cpu_seconds(who):
    usage = resource.getrusage(who)
    return usage.ru_utime + usage.ru_stime


def trial(seed, overlap, name):
    incremental, exact, order = POLICIES[name]
    batches = workload(seed, overlap)
    programs = [make_program(job["client"], job["values"]) for job in batches[0]]
    counter = {"nodes": 0, "workers": 0}
    samples = []
    ids = {}
    batch_ms = []
    with tempfile.TemporaryDirectory() as temp, execution_policy(incremental, exact, counter):
        store = Store(Path(temp) / "bench.sqlite3")
        cpu = [cpu_seconds(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
        for batch in batches:
            release = time.perf_counter_ns()
            queue = sorted(batch, key=lambda job: job["deadline_ms"]) if order == "edf" else batch
            for job in queue:
                client, revision, values = job["client"], job["revision"], job["values"]
                start = time.perf_counter_ns()
                workers, nodes = counter["workers"], counter["nodes"]
                if revision == 1:
                    record = store.create(programs[client]["title"], programs[client], values)
                    ids[client] = record["id"]
                else:
                    record = store.update(ids[client], values, revision - 1)
                # The success timestamp follows a fresh read of the durable revision
                # and the trusted oracle. Count a (client,revision) once.
                saved = store.get(ids[client])
                expected = reference(values)
                if (saved != record or saved["revision"] != revision or saved["values"] != values
                        or saved["results"] != expected):
                    raise AssertionError(f"unverified {name} seed {seed}, client {client} revision {revision}")
                done = time.perf_counter_ns()
                service = (done - start) / 1e6
                response = (done - release) / 1e6
                trace = saved["trace"]
                physical = counter["workers"] - workers
                evaluations = counter["nodes"] - nodes
                if physical != trace["dispatches"] or evaluations != len(trace["recomputed"]):
                    raise AssertionError("worker count or submitted node count disagrees with saved trace")
                external_hits = sum(hit["producer"] != saved["id"] for hit in trace["shared"].values())
                samples.append({"client": client, "revision": revision, "deadline_ms": job["deadline_ms"],
                                "response_ms": round(response, 4), "service_ms": round(service, 4),
                                "on_time": response <= job["deadline_ms"], "workers": physical,
                                "evaluated_nodes": evaluations, "local_reuse": len(trace["reused"]),
                                "exact_hits": len(trace["shared"]), "cross_objective_hits": external_hits,
                                "verified_result_sha256": vektor.digest(expected)})
            batch_ms.append(round((time.perf_counter_ns() - release) / 1e6, 4))
        cpu = [round(cpu_seconds(who) - before, 5) for who, before in
               zip((resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN), cpu)]
    return {"seed": seed, "overlap": overlap, "policy": name, "workload_sha256": vektor.digest(batches),
            "cpu_seconds": {"driver": cpu[0], "workers": cpu[1]}, "batch_ms": batch_ms,
            "driver_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "largest_worker_peak_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
            "jobs": samples}


def percentiles(values):
    ordered = sorted(values)
    return {f"p{p}": ordered[math.ceil(len(ordered) * p / 100) - 1] for p in (50, 95, 99)}


def summarize(trials):
    stats = []
    for overlap in (False, True):
        for name in POLICIES:
            selected = [run for run in trials if run["overlap"] == overlap and run["policy"] == name]
            jobs = [job for run in selected for job in run["jobs"]]
            elapsed = sum(sum(run["batch_ms"]) for run in selected) / 1000
            ontime = sum(job["on_time"] for job in jobs)
            updates = [job["service_ms"] for job in jobs if job["revision"] > 1]
            stats.append({"overlap": overlap, "policy": name, "verified": len(jobs),
                          "on_time": ontime, "deadline_misses": len(jobs) - ontime,
                          "verified_on_time_per_second": round(ontime / elapsed, 3),
                          "elapsed_s": round(elapsed, 4), "workers": sum(j["workers"] for j in jobs),
                          "evaluated_nodes": sum(j["evaluated_nodes"] for j in jobs),
                          "cross_objective_hits": sum(j["cross_objective_hits"] for j in jobs),
                          "service_ms": percentiles([job["service_ms"] for job in jobs]),
                          "repair_service_ms": percentiles(updates),
                          "response_ms": percentiles([job["response_ms"] for job in jobs])})
    return stats


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def host_metadata():
    files = ("engine.py", "store.py", "vektor.py", "composition.py", "registry.py",
             "sandbox.py", "_kern_worker.py")
    cgroup = {}
    for prop in ("cpu.max", "memory.max"):
        path = Path("/sys/fs/cgroup") / prop
        if path.is_file():
            cgroup[prop] = path.read_text().strip()
    return {"utc": datetime.now(timezone.utc).isoformat(), "kernel": platform.release(),
            "arch": platform.machine(), "driver_python": platform.python_version(),
            "worker_python": subprocess.check_output(["/usr/bin/python3", "--version"], text=True).strip(),
            "nice": os.getpriority(os.PRIO_PROCESS, 0), "affinity_cpus": len(os.sched_getaffinity(0)),
            "cgroup": cgroup, "runtime_sha256": {file: sha(RUNTIME / file) for file in files},
            "script_sha256": sha(Path(__file__)), "git_head_at_run": subprocess.check_output(
                ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--trial", nargs=3, metavar=("SEED", "OVERLAP", "POLICY"))
    args = parser.parse_args()
    if args.trial:
        seed, overlap, policy = args.trial
        print(json.dumps(trial(int(seed), overlap == "yes", policy)))
        return
    if not args.output:
        parser.error("--output is required")
    meta = host_metadata()
    cases = [(seed, overlap, policy) for seed in SEEDS for overlap in (False, True) for policy in POLICIES]
    random.Random(731).shuffle(cases)
    trials = []
    for seed, overlap, policy in cases:
        args_child = [sys.executable, __file__, "--trial", str(seed), "yes" if overlap else "no", policy]
        run = subprocess.run(args_child, capture_output=True, text=True, timeout=180)
        if run.returncode:
            raise RuntimeError(run.stderr)
        trials.append(json.loads(run.stdout))
    for seed in SEEDS:
        for overlap in (False, True):
            matched = [t for t in trials if t["seed"] == seed and t["overlap"] == overlap]
            if len({t["workload_sha256"] for t in matched}) != 1:
                raise AssertionError("unequal workload across policies")
    evidence = {"schema": 1, "environment": meta, "policies": POLICIES, "seeds": SEEDS,
                "dispatch_capacity": 1, "deadlines_ms": DEADLINES_MS,
                "summary": summarize(trials), "trials": trials}
    args.output.write_text(json.dumps(evidence, separators=(",", ":"), ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
