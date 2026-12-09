"""Recompute the reported aggregates from the retrieved, per-case ARM64 artifacts."""
import json
from pathlib import Path
import math
from statistics import median

ROOT = Path(__file__).parent


def read(path):
    return json.loads(path.read_text())


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def distribution(values):
    """Linear interpolation between consecutive sorted observations (inclusive)."""
    ordered = sorted(values)

    def percentile(p):
        at = p * (len(ordered) - 1)
        lo, hi = math.floor(at), math.ceil(at)
        return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (at - lo), 3)

    return {"minimum": ordered[0], "p25": percentile(.25), "median": median(ordered),
            "p75": percentile(.75), "p90": percentile(.9), "p95": percentile(.95), "maximum": ordered[-1]}


def summarize(scored):
    score, metrics = zip(*scored)
    retries = [(s, m) for s, m in scored if m["attempts"] == 2]
    return {
        "cases": len(score),
        "validated": sum(r["program_returned"] for r in score),
        "rejected": sum(not r["program_returned"] for r in score),
        "valid_but_semantically_wrong": sum(r["program_returned"] and not r["semantic_pass"] for r in score),
        "semantic": sum(r["semantic_pass"] for r in score),
        "semantic_and_verbatim_labels": sum(r["exact_labels_pass"] for r in score),
        "correct_points": sum(sum(p["pass"] for p in r["scenarios"]) for r in score),
        "registered_points": 3 * len(score),
        "attempt_1_semantic": sum(s["semantic_pass"] for s, m in scored if m["attempts"] == 1),
        "built_in_second_attempt": len(retries),
        "validated_after_retry": sum(s["program_returned"] for s, m in retries),
        "semantic_after_retry": sum(s["semantic_pass"] for s, m in retries),
        "semantic_and_labels_after_retry": sum(s["exact_labels_pass"] for s, m in retries),
        "total_seconds": distribution([m["total_seconds"] for m in metrics]),
        "worker_rss_kib": distribution([m["peak_model_rss_kib"] for m in metrics]),
    }


def results():
    totals = {}
    for variant in ("complete-2b", "optional-08"):
        case_dir = ROOT / variant / "suite"
        environment = read(case_dir / "environment.json")
        groups = environment["groups"]
        scores = read(case_dir / "scores.json")
        elapsed = {m["case"]: m for m in lines(case_dir / "measurements.jsonl")}
        programs = {r["case"]: r for r in lines(case_dir / "programs.jsonl")}
        assert len(scores) == len(programs) == len(elapsed) == len(groups) == 14
        assert {s["case"] for s in scores} == set(elapsed) == set(programs) == set(groups)
        rows = [(s, elapsed[s["case"]]) for s in scores]
        for s, m in rows:
            assert m["threads"] == 3 and m["child_reaped"] and m["peak_model_rss_kib"] > 0
            assert len(m["calls"]) == m["attempts"] and m["attempts"] in (1, 2)
            assert s["program_returned"] == ("program" in programs[s["case"]])
            assert not s["semantic_pass"] or s["defaults_ok"] and len(s["scenarios"]) == 3 and all(p["pass"] for p in s["scenarios"])
            assert not s["exact_labels_pass"] or s["semantic_pass"] and s["labels_ok"]
        totals[variant] = {g: summarize([(s, m) for s, m in rows if g == "all" or groups[s["case"]] == g])
                           for g in ("all", "original", "followup")}
    return totals


if __name__ == "__main__":
    print(json.dumps(results(), indent=2))
