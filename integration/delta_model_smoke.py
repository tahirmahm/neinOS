#!/usr/bin/env python3
"""Exercise model-dependent Intent repair through the daemon with a real local model."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from phase2_smoke import ok
from smoke import request, wait_for_daemon


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemon", required=True)
    parser.add_argument("--model", default="qwen2.5")
    parser.add_argument("--model-revision", required=True)
    args = parser.parse_args()
    binary = str(Path(args.daemon).resolve(strict=True))

    def node(identifier, dependencies, kind, **operation):
        return {"id": identifier, "dependencies": dependencies,
                "operation": {"type": kind, **operation}}

    definition = {
        "id": "model-report", "scope": "configured-project",
        "objective": "Report the approved button color and the total cost.",
        "constraints": ["Use only the supplied source facts."],
        "authorized_sources": ["buttons.txt", "costs.txt"],
        "required_capabilities": ["source.read", "model.reason", "artifact.create"],
        "update_triggers": [],
        "budget": {
            "max_model_calls": 2, "max_model_input_bytes": 4096,
            "max_model_output_bytes": 1500, "max_run_ms": 35000,
        },
        "nodes": [
            node("buttons", [], "source", name="buttons.txt", allow_missing=False),
            node("color", ["buttons"], "reason", template_version="button-summary-v1",
                 instruction="State the approved button color in one sentence."),
            node("costs", [], "source", name="costs.txt", allow_missing=False),
            node("total", ["costs"], "sum_integers"),
            node("combined", ["color", "total"], "concat", separator="\nTotal cost: "),
            node("report", ["combined"], "artifact"),
        ],
    }
    key = {"id": definition["id"]}

    with tempfile.TemporaryDirectory(prefix="neinos-delta-model-") as work:
        base = Path(work)
        project = base / "project"
        project.mkdir(mode=0o700)
        buttons = project / "buttons.txt"
        costs = project / "costs.txt"
        buttons.write_text("The approved button color is green.\n", encoding="utf-8")
        costs.write_text("3\n6\n", encoding="utf-8")
        environment = dict(
            os.environ, XDG_RUNTIME_DIR=work, XDG_DATA_HOME=str(base / "data"),
            NEINOS_PROJECT_ROOT=str(project), NEINOS_INDEX_ROOTS=str(project),
            NEINOS_INFERENCE_MODE="local", NEINOS_MODEL=args.model,
            NEINOS_MODEL_REVISION=args.model_revision,
        )
        socket = base / "neinos/core.sock"
        with subprocess.Popen([binary], env=environment) as process:
            try:
                wait_for_daemon(socket, process)
                ok(socket, "intents.save", {"intent": definition})
                initial = ok(socket, "intents.repair", key)
                assert initial["metrics"]["model_calls"] == 1, initial
                first = ok(socket, "intents.prepare",
                           key | {"node": "report", "output": "verified-report.txt"})
                assert "green" in first["text"].casefold() and "Total cost: 9" in first["text"], first

                costs.write_text("4\n9\n", encoding="utf-8")
                assert request(socket, "intents.approve", key | {"proposal": first["proposal"]})[
                    "error"
                ]["code"] == "source_changed"
                repaired = ok(socket, "intents.repair", key)
                assert repaired["metrics"]["model_calls"] == 0, repaired
                assert next(x for x in repaired["trace"] if x["node"] == "color")["reason"] == "reused"
                print("PASS cost change reused the prior model decision and recalculated the total")

                buttons.write_text("The approved button color is blue.\n", encoding="utf-8")
                changed = ok(socket, "intents.repair", key)
                assert changed["metrics"]["model_calls"] == 1, changed
                reviewed = ok(socket, "intents.prepare",
                              key | {"node": "report", "output": "verified-report.txt"})
                assert "blue" in reviewed["text"].casefold() and "Total cost: 13" in reviewed["text"], reviewed
                receipt = ok(socket, "intents.approve", key | {"proposal": reviewed["proposal"]})
                artifact = (project / "verified-report.txt").read_bytes()
                assert artifact == reviewed["text"].encode()
                assert receipt["content_sha256"] == hashlib.sha256(artifact).hexdigest()
                print("PASS changed source triggered new reasoning and verified artifact creation")
                print("LIVE reviewed artifact:", " ".join(reviewed["text"].split()))
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
