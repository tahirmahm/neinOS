#!/usr/bin/env python3
"""Compare matched scheduling policies with real managed grants, fsyncs and isolated workers."""
import argparse
from contextlib import ExitStack
from datetime import datetime
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
import uuid

import run
import maintenance
import sandbox

POLICIES = ("combined_fifo", "combined_horizon_edf", "vektor")
SCENARIOS = ("disjoint", "fanout", "burst")
SEEDS = (977, 1439, 2039)
BLACKOUT = .87


def plan(seed, scenario):
    rng = random.Random(seed)
    if scenario == "burst":
        classes = [("background", 0)] * 4 + [("volatile", 0)] * 4
        classes += [("urgent", wave) for wave in range(5) for _ in range(4)]
    else:
        classes = [("steady", 0)] * 20
    rows = []
    shared_sample = rng.randrange(3, 30)
    for i, (kind, wave) in enumerate(classes):
        # Distinct source identities guarantee disjoint managed signatures.
        source = i if scenario == "disjoint" else int(kind == "volatile")
        rate = 3 + i if scenario == "disjoint" else 3
        rows.append(dict(client=i, kind=kind, wave=wave, source=source,
                         sample=shared_sample + source*31, rate=rate,
                         deadline=1 if kind == "urgent" else 60,
                         age=1 if kind == "volatile" else 60))
    return rows


def program(sample, rate):
    return {"version": 1, "title": "Monitored batch", "fields": [
        {"id": "sample", "label": "Sample", "kind": "number", "default": sample},
        {"id": "rate", "label": "Rate", "kind": "number", "default": rate}],
        "outputs": [{"id": name, "label": name.capitalize(), "op": op, "args": args}
                    for name, op, args in [("fixed", "add", ["rate", "rate"]),
                                          ("part", "multiply", ["sample", "rate"]),
                                          ("total", "add", ["part", "fixed"])]]}


def oracle(sample, rate):
    return {"fixed": rate*2, "part": sample*rate, "total": (sample+2)*rate}


def baseline(policy):
    if policy == "combined_fifo":
        return lambda r: (r["issued_at"], r["target_id"])
    if policy == "combined_horizon_edf":
        # Identical incremental, sharing, window checks, priority and worker capacity.
        # Only starvation credit differs from the native scheduler.
        return lambda r: (min(r["deadline_at"], r["fresh_until"]), -r["priority"],
                          r["next_due"], r["target_id"])
    raise ValueError(policy)


def exercise(seed, scenario, policy, path):
    specs = plan(seed, scenario)
    stable = random.Random(seed ^ 9101)
    service = maintenance.Maintenance(path)
    store = service.store
    sources, targets, grants, journal = {}, {}, {}, []
    # Deterministic IDs make a tied native ordering repeatable across policies.
    def identifier():
        return uuid.UUID(int=stable.getrandbits(128), version=4)
    with patch.object(uuid, "uuid4", identifier):
        for row in specs:
            key = row["source"]
            if key not in sources:
                sources[key] = store.create(f"Source {key}", program(row["sample"], 2))
            record = store.create(f"Demand {row['client']}", program(0, row["rate"]))
            targets[record["id"]] = row
    if scenario == "burst":
        # Age one observation before demand arrives. This is a real time hold
        # on the old reading, outside the measured interval.
        oldest = datetime.fromisoformat(sources[1]["updated_at"]).timestamp()
        time.sleep(max(0, oldest + 1.055 - time.time()))
    start = time.time()
    mono_start = time.monotonic()
    worker_pids = []
    bypasses_before_claim = {}
    next_pid = 0
    original_launch = subprocess.Popen
    original_finish = service._finish
    last_round = 0
    round_index = 0

    def observe_launch(argv, *args, **kwargs):
        proc = original_launch(argv, *args, **kwargs)
        assert argv[-1] == str(sandbox._WORKER)
        worker_pids.append(proc.pid)
        return proc

    def verify_finish(job, updated, error, counts, hits=(), observed_limit=None):
        nonlocal next_pid
        state = original_finish(job, updated, error, counts, hits, observed_limit)
        owner = job.target["id"]
        row = targets[owner]
        src = sources[row["source"]]
        saved = store.get(owner)
        status = service.status(owner)
        attempt, = status["attempts"]
        pids = worker_pids[next_pid:]
        next_pid = len(worker_pids)
        assert len(pids) == counts[0] == attempt["dispatches"]
        assert attempt["state"] == state and status["remaining"] == 0
        assert attempt["source_revision"] == src["revision"] and job.source == (src["id"], src["revision"], "part")
        assert job.observations == {src["id"]: src["revision"]}
        initial = oracle(0, row["rate"])
        expected = oracle(row["sample"]*2, row["rate"])
        if state == "committed":
            assert saved["results"] == expected and saved["revision"] == 2
            assert saved["provenance"]["managed_inputs"]["sample"] == list(job.source)
            assert saved["trace"]["reused"] == ["fixed"]
            assert attempt["finished"] < min(attempt["deadline_at"], attempt["fresh_until"])
        else:
            assert state in ("late", "too_old") and saved["revision"] == 1 and saved["results"] == initial
            assert attempt["finished"] >= min(attempt["deadline_at"], attempt["fresh_until"])
        verified = time.time()
        assert bypasses_before_claim[owner] == round_index-row["wave"]
        grant = grants[owner]
        observed = datetime.fromisoformat(src["updated_at"]).timestamp()
        release = max(grant["issued_at"], observed)
        fresh = state == "committed" and verified < min(attempt["deadline_at"], attempt["fresh_until"])
        journal.append(dict(client=row["client"], wave=row["wave"], kind=row["kind"], round=round_index,
                            bypasses=bypasses_before_claim[owner], owner=owner, source=job.source,
                            source_value=row["sample"]*2, source_at=observed, release=release,
                            attempt=job.token, deadline=attempt["deadline_at"], fresh_until=attempt["fresh_until"],
                            claimed=attempt["started"], decision=attempt["finished"], verified=verified,
                            response_ms=round((verified-release)*1000, 4), state=state,
                            fresh_authorized_on_time=fresh, revision=saved["revision"],
                            shared_nodes=sorted(hits), worker_pids=pids, actual=saved["results"],
                            result_sha256=run.vektor.digest(saved["results"])))
        return state

    with ExitStack() as stack:
        stack.enter_context(patch.object(subprocess, "Popen", observe_launch))
        stack.enter_context(patch.object(service, "_finish", verify_finish))
        if policy != "vektor":
            stack.enter_context(patch.object(maintenance, "_rank", baseline(policy)))
        while len(journal) < len(specs):
            for owner, row in targets.items():
                if row["wave"] != round_index:
                    continue
                source = sources[row["source"]]
                grants[owner] = service.authorize(owner, "sample", source["id"], "part",
                    target_revision=1, source_revision=1, min_interval=1, max_runs=1,
                    ttl_seconds=120, deadline_seconds=row["deadline"], max_age_seconds=row["age"])
            if scenario == "burst" and round_index == 0:
                # The ready worker is unavailable for the same real interval across all policies.
                time.sleep(BLACKOUT)
            with store._connect() as db:
                bypasses_before_claim = dict(db.execute("SELECT target_id,bypasses FROM maintenance WHERE state='waiting'"))
            completed = service.run_once()
            assert 0 < len(completed) <= maintenance.BATCH
            assert len(journal)-last_round == len(completed)
            last_round = len(journal)
            round_index += 1
        assert service.run_once() == []
    elapsed = time.monotonic()-mono_start
    assert len(set(j["owner"] for j in journal)) == len(specs)
    return dict(seed=seed, scenario=scenario, policy=policy, workload_sha256=run.vektor.digest(specs),
                start=start, elapsed_s=elapsed, jobs=journal)


def aggregate(trials):
    rows = []
    for scenario in SCENARIOS:
        for policy in POLICIES:
            selected = [r for r in trials if r["scenario"] == scenario and r["policy"] == policy]
            jobs = [job for r in selected for job in r["jobs"]]
            elapsed = sum(r["elapsed_s"] for r in selected)
            fresh = sum(job["fresh_authorized_on_time"] for job in jobs)
            bg = [j for j in jobs if j["kind"] == "background"]
            rows.append(dict(scenario=scenario, policy=policy, offered=len(jobs), elapsed_s=round(elapsed,4),
                committed=sum(j["state"]=="committed" for j in jobs), verified_fresh=fresh,
                fresh_per_s=round(fresh/elapsed,3), offered_per_s=round(len(jobs)/elapsed,3),
                late=sum(j["state"]=="late" for j in jobs), too_old=sum(j["state"]=="too_old" for j in jobs),
                verification_window_misses=sum(j["state"]=="committed" and not j["fresh_authorized_on_time"] for j in jobs),
                workers=sum(len(j["worker_pids"]) for j in jobs), shared_nodes=sum(len(j["shared_nodes"]) for j in jobs),
                response_ms=run.percentiles([j["response_ms"] for j in jobs]),
                max_bypasses=max(j["bypasses"] for j in jobs),
                bg_max_bypasses=max((j["bypasses"] for j in bg), default=None),
                bg_max_response_ms=max((j["response_ms"] for j in bg), default=None)))
    return rows


def verify(data):
    cases = {(s,k,p) for s in SEEDS for k in SCENARIOS for p in POLICIES}
    seen = set()
    for trial in data["trials"]:
        key = (trial["seed"], trial["scenario"], trial["policy"])
        assert key in cases and key not in seen
        seen.add(key)
        specs = plan(key[0], key[1])
        assert trial["workload_sha256"] == run.vektor.digest(specs)
        assert {j["client"] for j in trial["jobs"]} == set(range(len(specs)))
        assert len(trial["jobs"]) == len(specs) == len({j["attempt"] for j in trial["jobs"]})
        pids = [p for j in trial["jobs"] for p in j["worker_pids"]]
        assert len(pids) == len(set(pids))
        for j in trial["jobs"]:
            row=specs[j["client"]]
            assert j["wave"] == row["wave"] and j["kind"] == row["kind"]
            assert j["bypasses"] == j["round"]-row["wave"] >= 0
            assert j["release"] <= j["claimed"] <= j["decision"] <= j["verified"]
            assert math.isclose(j["deadline"], j["release"]+row["deadline"], rel_tol=0, abs_tol=.001)
            assert math.isclose(j["fresh_until"], j["source_at"]+row["age"], rel_tol=0, abs_tol=.001)
            assert j["response_ms"] == round(1000*(j["verified"]-j["release"]),4)
            assert j["source_value"] == row["sample"]*2
            assert j["actual"] == oracle(j["source_value"] if j["state"]=="committed" else 0,row["rate"])
            assert j["result_sha256"] == run.vektor.digest(j["actual"])
            assert j["fresh_authorized_on_time"] == (j["state"]=="committed" and j["verified"]<min(j["deadline"],j["fresh_until"]))
            assert j["revision"] == (2 if j["state"]=="committed" else 1)
    assert seen == cases and aggregate(data["trials"]) == data["summary"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--trial", nargs=3)
    args = parser.parse_args()
    if args.verify:
        data=json.loads(args.verify.read_text())
        verify(data)
        print(f"Verified {len(data['trials'])} trials and {sum(r['offered'] for r in data['summary'])} unique demands across trials")
        return
    if args.trial:
        seed,scenario,policy=args.trial
        with tempfile.TemporaryDirectory() as directory:
            result = exercise(int(seed), scenario, policy, Path(directory)/"objectives.db")
        print(json.dumps(result, separators=(",",":")))
        return
    if not args.output or args.output.exists():
        parser.error("Pass a fresh --output path")
    meta = run.host_metadata()
    meta["harness_sha256"] = run.sha(Path(__file__))
    meta["native_policy_sha256"] = run.sha(run.RUNTIME/"maintenance.py")
    meta["closure_sha256"] = run.sha(run.RUNTIME/"observation_closure.py")
    meta["affinity"] = sorted(os.sched_getaffinity(0))
    cases=[(str(s),k,p) for s in SEEDS for k in SCENARIOS for p in POLICIES]
    random.Random(731).shuffle(cases)
    trials = []
    for case in cases:
        result = subprocess.run([sys.executable,__file__,"--trial",*case],capture_output=True,text=True,check=True)
        trials.append(json.loads(result.stdout))
    evidence=dict(environment=meta, seeds=SEEDS, planning_order_seed=731, slots=1, batch=maintenance.BATCH,
                  blackout_s=BLACKOUT, trials=trials, summary=aggregate(trials))
    verify(evidence)
    args.output.write_text(json.dumps(evidence,separators=(",",":"))+"\n")


if __name__ == "__main__":
    main()
