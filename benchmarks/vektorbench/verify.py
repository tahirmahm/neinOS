#!/usr/bin/env python3
"""Check recorded workloads, per-job oracle hashes and published aggregate counts."""

import argparse
import json
from pathlib import Path

import run


def verify(data):
    seeds, policies = data["seeds"], data["policies"]
    expected_cases = {(seed, overlap, name) for seed in seeds for overlap in (False, True) for name in policies}
    seen = set()
    jobs = workers = 0
    for result in data["trials"]:
        case = (result["seed"], result["overlap"], result["policy"])
        if case in seen:
            raise ValueError(f"duplicate trial {case}")
        seen.add(case)
        plan = run.workload(case[0], case[1])
        if run.vektor.digest(plan) != result["workload_sha256"]:
            raise ValueError(f"workload digest failed for {case}")
        expected = []
        for batch in plan:
            ordered = sorted(batch, key=lambda x: x["deadline_ms"]) if policies[case[2]][2] == "edf" else batch
            expected.extend(ordered)
        for job, actual in zip(expected, result["jobs"], strict=True):
            for field in ("client", "revision", "deadline_ms"):
                if job[field] != actual[field]:
                    raise ValueError(f"job identity or order changed for {case}")
            oracle = run.reference(job["values"])
            if run.vektor.digest(oracle) != actual["verified_result_sha256"]:
                raise ValueError(f"incorrect result in {case}")
            total = actual["evaluated_nodes"] + actual["exact_hits"] + actual["local_reuse"]
            if total != len(oracle) or actual["workers"] != int(actual["evaluated_nodes"] > 0):
                raise ValueError(f"dispatch accounting failed for {case}")
            if actual["cross_objective_hits"] > actual["exact_hits"]:
                raise ValueError(f"invalid hit counts in {case}")
            # response_ms is stored at 0.1 microsecond precision.
            margin = actual["deadline_ms"] - actual["response_ms"]
            if abs(margin) > 0.00005 and (margin >= 0) != actual["on_time"]:
                raise ValueError(f"deadline accounting failed for {case}")
            workers += actual["workers"]
            jobs += 1
    if seen != expected_cases or run.summarize(data["trials"]) != data["summary"]:
        raise ValueError("trial coverage or summary mismatch")
    print(f"Verified {len(seen)} trials, {jobs} revisions, {workers} worker launches")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    verify(json.loads(parser.parse_args().evidence.read_text()))
