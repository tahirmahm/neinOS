#!/usr/bin/env python3
"""Real private-socket smoke for scoped DELTA, Fabric and optional embeddings."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from smoke import request, wait_for_daemon


def ok(socket, method, params):
    reply = request(socket, method, params)
    assert "result" in reply, reply
    return reply["result"]


def intent():
    def node(identifier, dependencies, operation, **args):
        return {"id": identifier, "dependencies": dependencies,
                "operation": {"type": operation, **args}}

    return {
        "id": "project-check", "scope": "configured-project",
        "objective": "Verify the project total from the raw rows.",
        "constraints": ["Preserve the source documents."],
        "authorized_sources": ["brief.txt", "costs.txt"],
        "required_capabilities": ["source.read", "artifact.create"],
        "update_triggers": [],
        "budget": {
            "max_model_calls": 0, "max_model_input_bytes": 4096,
            "max_model_output_bytes": 4096, "max_run_ms": 15000,
        },
        "nodes": [
            node("brief", [], "source", name="brief.txt", allow_missing=False),
            node("clean", ["brief"], "normalize_whitespace"),
            node("costs", [], "source", name="costs.txt", allow_missing=False),
            node("sum", ["costs"], "sum_integers"),
            node("budget", ["sum"], "verify_at_most", maximum=100),
            node("combined", ["clean", "sum"], "concat", separator="\nTotal: "),
            node("report", ["combined", "budget"], "artifact"),
        ],
    }


def exercise_delta(socket, project):
    key = {"id": "project-check"}
    definition = ok(socket, "intents.save", {"intent": intent()})
    assert definition["revision"] == 1
    original = ok(socket, "intents.repair", key)
    assert original["metrics"]["model_calls"] == 0
    before = ok(socket, "intents.prepare", key | {"node": "report", "output": "draft.txt"})
    assert "Total: 9" in before["text"], before
    (project / "costs.txt").write_text("4\n25\n", encoding="utf-8")
    stale = request(socket, "intents.approve", key | {"proposal": before["proposal"]})
    assert stale["error"]["code"] == "source_changed", stale
    assert not (project / "draft.txt").exists()
    repaired = ok(socket, "intents.repair", key)
    decisions = {node["node"]: node for node in repaired["trace"]}
    assert decisions["clean"]["reason"] == "reused", decisions
    assert decisions["costs"]["reason"] == "observation_changed", decisions
    full = ok(socket, "intents.repair", key | {"full": True})
    assert full["trace"][-1]["output_digest"] == decisions["report"]["output_digest"]
    ready = ok(socket, "intents.prepare", key | {"node": "report", "output": "project-total.txt"})
    assert "Total: 29" in ready["text"], ready
    effect = ok(socket, "intents.approve", key | {"proposal": ready["proposal"]})
    artifact = (project / "project-total.txt").read_bytes()
    assert artifact == ready["text"].encode()
    assert effect["content_sha256"] == hashlib.sha256(artifact).hexdigest()
    assert "error" in request(socket, "intents.approve", key | {"proposal": ready["proposal"]})
    print("PASS scoped Intent repair, reuse, full-equivalent digest, stale denial, verified create-new receipt")
    return effect


def exercise_plugin(socket, example):
    manifest = json.loads(example.read_text(encoding="utf-8"))
    plugin = {"id": manifest["id"]}
    installed = ok(socket, "plugins.install", {"manifest": manifest})
    assert installed["state"] == "inactive"
    call = plugin | {"text": "  A   bounded\n document.  "}
    assert "error" in request(socket, "plugins.invoke", call)
    ok(socket, "plugins.activate", plugin)
    invoked = ok(socket, "plugins.invoke", call)
    assert invoked["output"]["text"] == "A bounded document.", invoked
    ok(socket, "plugins.revoke", plugin)
    assert "error" in request(socket, "plugins.invoke", call)
    assert "error" in request(socket, "plugins.activate", plugin)
    ok(socket, "plugins.remove", plugin)
    assert ok(socket, "plugins.list", {})["plugins"] == []
    print("PASS explicit plugin install, invoke, revoke and removal")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugin", type=Path, required=True)
    parser.add_argument("--semantic", action="store_true", help="use explicit BGE loopback fixture")
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="neinos-phase2-") as work:
        base = Path(work)
        project = base / "project"
        project.mkdir(mode=0o700)
        (project / "brief.txt").write_text("  Project  ledger\n", encoding="utf-8")
        (project / "costs.txt").write_text("4\n5\n", encoding="utf-8")
        environment = dict(
            os.environ, XDG_RUNTIME_DIR=work, XDG_DATA_HOME=str(base / "data"),
            NEINOS_PROJECT_ROOT=str(project), NEINOS_INDEX_ROOTS=str(project),
            NEINOS_INFERENCE_MODE="disabled",
        )
        if args.semantic:
            (project / "aviation.txt").write_text(
                "Aviation captains operate passenger aircraft and guide flight crews.",
                encoding="utf-8",
            )
            (project / "baking.txt").write_text(
                "Sourdough bakers knead dough before baking bread.", encoding="utf-8",
            )
            environment.update(NEINOS_EMBED_ADDRESS="127.0.0.1:11435", NEINOS_EMBED_MODEL="bge-small")
        socket = base / "neinos/core.sock"
        with subprocess.Popen(args.command, env=environment) as process:
            try:
                wait_for_daemon(socket, process)
                assert ok(socket, "system.health", {})["status"] == "ok"
                assert "error" in request(socket, "files.read", {"path": "../data/agent-runs.db"})
                if args.semantic:
                    query = {"query": "Who flies commercial planes?", "limit": 4}
                    assert ok(socket, "memory.search", query)["hits"] == []
                    hits = ok(socket, "memory.semantic", query)["hits"]
                    assert hits and hits[0]["path"].endswith("aviation.txt"), hits
                    (project / "aviation.txt").unlink()
                    assert all(not hit["path"].endswith("aviation.txt")
                               for hit in ok(socket, "memory.semantic", query)["hits"])
                    print("PASS real BGE paraphrase ranking and deleted-source exclusion")
                first_hits = ok(socket, "memory.search", {"query": "ledger", "limit": 2})["hits"]
                assert first_hits and first_hits[0]["path"].endswith("brief.txt")
                (project / "transit.txt").write_text("Invitations to the tramway.", encoding="utf-8")
                assert ok(socket, "memory.search", {"query": "tramway", "limit": 2})["hits"]
                (project / "transit.txt").unlink()
                assert not ok(socket, "memory.search", {"query": "tramway", "limit": 2})["hits"]
                print("PASS event-driven FTS creation and deletion")
                receipt = exercise_delta(socket, project)
                exercise_plugin(socket, args.plugin)
            finally:
                process.terminate()
        with subprocess.Popen(args.command, env=environment) as process:
            try:
                wait_for_daemon(socket, process)
                stored = ok(socket, "intents.inspect", {"id": "project-check"})
                assert stored["effects"][0]["content_sha256"] == receipt["content_sha256"]
                assert stored["previous_runs"]
                ok(socket, "intents.set_status", {"id": "project-check", "revision": stored["revision"],
                                                "status": "revoked"})
                assert "error" in request(socket, "intents.repair", {"id": "project-check"})
                print("PASS Intent history, receipt and revocation across a daemon restart")
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
