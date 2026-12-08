#!/usr/bin/env python3
"""Exercise the local model, daemon and approval broker with synthetic documents."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time

from smoke import request, wait_for_daemon


def result(socket, method, params):
    reply = request(socket, method, params)
    assert "result" in reply, reply
    return reply["result"]


def draft(socket, output):
    run = result(socket, "agents.start", {
        "objective": ("Read both release.txt and cutoff.txt before drafting. "
                      "Report the approved button color and deployment time. Cite both filenames."),
        "output": output,
    })
    for _ in range(280):
        status = result(socket, "agents.status", {"id": run["id"]})
        if status["state"] == "awaiting_approval":
            return status
        assert status["state"] == "running", status
        time.sleep(0.20)
    raise TimeoutError("agent did not produce a draft")


def approve(socket, status, proposal=None):
    return request(socket, "agents.approve", {
        "id": status["id"],
        "proposal": proposal if proposal is not None else status["draft"]["proposal"],
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daemon", required=True)
    parser.add_argument("--model", default="qwen2.5")
    args = parser.parse_args()
    binary = str(Path(args.daemon).resolve(strict=True))

    with tempfile.TemporaryDirectory(prefix="neinos-agent-") as work:
        base = Path(work)
        project = base / "project"
        project.mkdir(mode=0o700)
        release = project / "release.txt"
        release.write_text("Approved release button color: green.\n", encoding="utf-8")
        (project / "cutoff.txt").write_text(
            "Deployment begins at 09:30 UTC.\n", encoding="utf-8")
        environment = dict(
            os.environ, XDG_RUNTIME_DIR=work, XDG_DATA_HOME=str(base / "data"),
            NEINOS_PROJECT_ROOT=str(project), NEINOS_INDEX_ROOTS=str(project),
            NEINOS_INFERENCE_MODE="local", NEINOS_MODEL=args.model,
        )
        socket = base / "neinos/core.sock"
        with subprocess.Popen([binary], env=environment) as process:
            try:
                wait_for_daemon(socket, process)
                assert result(socket, "system.health", {})["status"] == "ok"
                description = result(socket, "capability.describe", {"method": "agents.approve"})
                assert "proposal.approval" in description["permissions"]
                assert "error" in request(socket, "files.read", {"path": "../data/agent-runs.db"})
                assert "error" in request(socket, "agents.start", {
                    "objective": "Read the documents.", "output": "../escape.md"
                })

                first = draft(socket, "report.md")
                report = first["draft"]["text"]
                assert "green" in report.casefold() and "09:30" in report, (report, first["history"])
                assert {source["path"] for source in first["draft"]["sources"]} == {
                    "release.txt", "cutoff.txt",
                }, first["draft"]
                assert first["history"]["model_calls"] >= 3, first["history"]
                target = project / "report.md"
                assert not target.exists()
                assert approve(socket, first, "0" * 64)["error"]["code"] == "denied"
                assert not target.exists()
                receipt = approve(socket, first)["result"]["receipt"]
                assert target.read_text(encoding="utf-8") == report
                assert receipt["version"] == hashlib.sha256(target.read_bytes()).hexdigest()
                assert "error" in approve(socket, first)
                print("PASS real tool selection, two approved reads, draft review, one-shot publish, digest check")
                print("LIVE reported facts:", " ".join(report.split()))

                stale = draft(socket, "stale.md")
                release.write_text("Approved release button color: blue.\n", encoding="utf-8")
                assert approve(socket, stale)["error"]["code"] == "source_changed"
                assert not (project / "stale.md").exists()
                print("PASS source edit invalidates draft")

                existing = draft(socket, "conflict.md")
                conflict = project / "conflict.md"
                conflict.write_text("Human-owned output.\n", encoding="utf-8")
                assert approve(socket, existing)["error"]["code"] == "destination_exists"
                assert conflict.read_text(encoding="utf-8") == "Human-owned output.\n"
                print("PASS create-new preserves a concurrent human output")

                cancel = draft(socket, "cancelled.md")
                result(socket, "permissions.revoke", {"id": cancel["id"]})
                assert "error" in approve(socket, cancel)
                assert not (project / "cancelled.md").exists()
                print("PASS revoked draft cannot publish")
            finally:
                process.terminate()

        with subprocess.Popen([binary], env=environment) as process:
            try:
                wait_for_daemon(socket, process)
                record = result(socket, "agents.status", {"id": first["id"]})
                assert record["state"] == "succeeded" and record["receipt"] == receipt
                assert "draft" not in record
                print("PASS execution receipt survives daemon restart")
            finally:
                process.terminate()


if __name__ == "__main__":
    main()
