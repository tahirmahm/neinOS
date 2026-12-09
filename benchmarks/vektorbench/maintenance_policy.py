#!/usr/bin/env python3
"""Measure four bounded outcomes of the production grant scheduler on the local host."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys
import tempfile
import time
from unittest.mock import patch

KERN = Path(__file__).resolve().parents[2] / "components" / "kern"
sys.path.insert(0, str(KERN))

from maintenance import Maintenance
import sandbox


def program(value):
    return {"version": 1, "title": "Timing sample",
            "fields": [{"id": "sample", "label": "Sample", "kind": "number", "default": value}],
            "outputs": [{"id": "sum", "label": "Sum", "op": "add", "args": ["sample", "sample"]}]}


def exercise(path):
    service = Maintenance(path)
    store = service.store
    source = store.create("Watch sample", program(9))
    cases = []
    for case in ("on_time", "late_at_final_fence", "expired_input", "revoked_after_execution"):
        client = store.create(case, program(0))
        timing = {"deadline_seconds": 1 if case == "late_at_final_fence" else 45}
        if case == "expired_input":
            timing["max_age_seconds"] = 1
        service.authorize(client["id"], "sample", source["id"], "sum", target_revision=1, source_revision=1,
                          max_runs=1, **timing)
        publish = store._publish
        dispatch = sandbox.run
        launches = 0
        delay = 0.0

        def observe_worker(graph, fields):
            nonlocal launches
            outputs = dispatch(graph, fields)
            launches += 1
            if case == "revoked_after_execution":
                service.revoke(client["id"])
            return outputs

        def staged_write(db, record, revision):
            nonlocal delay
            publish(db, record, revision)
            if case == "late_at_final_fence":
                limit = db.execute("SELECT deadline_at FROM maintenance_attempt WHERE target_id=?",
                                   (client["id"],)).fetchone()[0]
                delay = max(0, limit + .05 - time.time())
                time.sleep(delay)

        began = time.monotonic()
        with patch.object(sandbox, "run", observe_worker), patch.object(store, "_publish", staged_write):
            outcome, = service.run_once()
        elapsed = time.monotonic() - began
        saved = store.get(client["id"])
        state = service.status(client["id"])
        attempt, = state["attempts"]
        data = {"case": case, "outcome": outcome["outcome"], "journal_state": attempt["state"],
                "elapsed_s": round(elapsed, 6), "deliberate_delay_s": round(delay, 6),
                "source_revision": attempt["source_revision"], "committed_target_revision": saved["revision"],
                "value": saved["results"]["sum"], "worker_calls": launches, "budget_remaining": state["remaining"],
                "deadline_at": attempt["deadline_at"], "fresh_until": attempt["fresh_until"],
                "started": attempt["started"], "finished": attempt["finished"]}
        expected = {"on_time": ("committed", "committed", 2, 36, 1),
                    "late_at_final_fence": ("late", "late", 1, 0, 1),
                    "expired_input": ("too_old", "too_old", 1, 0, 0),
                    "revoked_after_execution": ("cancelled", "revoked", 1, 0, 1)}[case]
        actual = (data["outcome"], data["journal_state"], saved["revision"], data["value"], launches)
        if actual != expected or attempt["dispatches"] != launches or state["remaining"] != 0:
            raise AssertionError(data)
        cases.append(data)
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as root:
        cases = exercise(Path(root) / "policy.db")
    evidence = {"utc": datetime.now(timezone.utc).isoformat(), "host": platform.machine(),
                "kernel": platform.release(), "python": platform.python_version(),
                "module_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                  (KERN/"maintenance.py", KERN/"observation_closure.py", KERN/"vektor.py", KERN/"store.py")},
                "cases": cases}
    args.output.write_text(json.dumps(evidence, indent=2) + "\n")
