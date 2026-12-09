"""Generate once per frozen worksheet. Grade the anonymous programs with the installed isolated worker."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile

sys.path.insert(0, "/tmp")
from trial import check_limits, profile
from models import ModelManager, RUNTIME
from synthesis import SynthesisError, synthesize

OUT = Path("/mnt")
HASHES = {
    "oracle.json": "2c084f72ef7826d77e0574d650b1f7f85465cc30f5d599612568f94d848360e8",
    "oracle-extra.json": "66afffc812d3acc9746720969ff7374f04daedc5dfb675747f362a025e592994",
    "new-holdout.json": "5e7bcf004f4d72bae6df4c7fe9e6faf4e67d0850d1562eafa9813ea1b525e208",
    "score.py": "0c39fca577300254570aa55a20ab3c5ebdf0ce690e7a1fdc896b7465a532126a",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")


def append(path, data):
    with path.open("a") as stream:
        stream.write(json.dumps(data, allow_nan=False) + "\n")


def registered():
    paths = {name: Path("/tmp") / name for name in HASHES}
    assert all(digest(path) == HASHES[name] for name, path in paths.items()), "Oracle or grader hash changed"
    old = json.loads(paths["oracle.json"].read_text())["cases"] + json.loads(paths["oracle-extra.json"].read_text())["cases"]
    groups = {"original": [c for c in old if c["id"] != "soundings"],
              "followup": json.loads(paths["new-holdout.json"].read_text())["cases"]}
    cases = groups["original"] + groups["followup"]
    assert len(groups["original"]) == 8 and len(groups["followup"]) == 6 and len({c["id"] for c in cases}) == 14
    assert all(len(c["points"]) == 3 for c in cases)
    return cases, {c["id"]: group for group, rows in groups.items() for c in rows}


def grade(cases, programs):
    # Use the frozen scorer's typed equality, binding order and label policy.
    # Change only its evaluator import so every observation invokes the installed
    # sandbox worker, including the default scenario with no explicit overrides.
    with tempfile.TemporaryDirectory() as working:
        folder = Path(working)
        source = Path("/tmp/score.py").read_text()
        assert source.count("from engine import evaluate") == 1
        grader = folder / "grade_with_worker.py"
        grader.write_text(source.replace("from engine import evaluate", "from sandbox import run as evaluate"))
        write(folder / "oracle.json", {"cases": cases})
        for row in programs:
            append(folder / "anonymous.jsonl", row)
        old_args = sys.argv
        try:
            sys.argv = [str(grader), str(folder)]
            runpy.run_path(str(grader), run_name="__main__")
        finally:
            sys.argv = old_args
        scored = json.loads((folder / "blind-scores.json").read_text())
        assert len(scored) == 14
        return scored


def main():
    (variant,) = sys.argv[1:]
    case_list, groups = registered()
    limits = profile()
    check_limits(limits)
    runtime_digest = digest(RUNTIME)
    assert runtime_digest == "37f3ae5f2f9cf1e3711951f3c7438bed662b60043e372439fc7acfa62dd20559"
    source = Path("/usr/share/doc/neinos/llama.cpp-SOURCE").read_text().splitlines()[0]
    assert "b13077" in source
    manager = ModelManager()
    assert manager.selected() == "qwen3.5-2b"
    if variant == "optional-08":
        manager.install("qwen3.5-0.8b", "/tmp/alternative.gguf")
        manager.select("qwen3.5-0.8b")
    elif variant != "complete-2b":
        raise ValueError("unexpected variant")
    selected = next(row for row in manager.status()["models"] if row["selected"])
    write(OUT / "environment.json", {"limits": limits, "runtime_sha256": runtime_digest, "runtime_source": source,
          "model": {k: selected[k] for k in ("id", "bytes", "sha256", "bundled")}, "sources": HASHES, "groups": groups})
    programs = []
    for case in case_list:
        row = {"case": case["id"], "alias": "candidate"}
        stats = {}
        try:
            row["program"] = synthesize(case["prompt"], manager=manager, metrics=stats)
        except SynthesisError as exc:
            row["error"] = str(exc)[:240]
        # Never pass expected values, prompts from other cases, the oracle's labels,
        # compiler options, routing hints or validation feedback from this scorer.
        assert stats["profile"] == "adaptive" and stats["threads"] == 3
        assert stats["child_reaped"] and stats["model_sha256"] == selected["sha256"]
        calls = [{"attempt": call["attempt"], "seconds": call["seconds"], "usage": call.get("tokens", {}),
                  "validation_error": call.get("validation_error")} for call in stats["calls"]]
        assert 1 <= len(calls) <= 2
        measurements = {k: stats[k] for k in ("total_seconds", "verify_seconds", "start_seconds", "attempts",
                                               "peak_model_rss_kib", "child_reaped", "threads")}
        append(OUT / "measurements.jsonl", {"case": case["id"], **measurements, "calls": calls})
        append(OUT / "programs.jsonl", row)
        programs.append(row)
        print(f"Finished {groups[case['id']]} case {case['id']}", flush=True)
    scores = grade(case_list, programs)
    write(OUT / "scores.json", scores)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        write(OUT / "harness-error.json", {"type": type(exc).__name__, "message": str(exc)[:350]})
        raise
