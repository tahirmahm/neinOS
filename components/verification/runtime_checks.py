#!/usr/bin/env python3
"""Exercise Delta authorization from a separate Unix client and a fake provider."""

import argparse
import contextlib
import hashlib
import http.server
import json
import os
from pathlib import Path
import socket
import stat
import subprocess
import tempfile
import threading
import time

FRAME_LIMIT = 65536
FIXTURE_MODEL = "verification-fixture"
SOURCE_TEXT = "Synthetic verification document: the checked value is 37."
DRAFT_TEXT = "Fixture-only report generated from the synthetic document."


class Verification:
    def __init__(self):
        self.items = []

    def pass_check(self, name, **detail):
        self.items.append({"check": name, "status": "pass", **detail})


class Provider(http.server.BaseHTTPRequestHandler):
    """A scripted transport fixture. Its responses are never release inference evidence."""

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= 131072:
            self.send_error(413)
            return
        request = json.loads(self.rfile.read(size))
        if request.get("model") != FIXTURE_MODEL or request.get("tools"):
            self.send_error(400)
            return
        try:
            state = json.loads(request["messages"][0]["content"].split("\n", 1)[1])
        except (IndexError, KeyError, TypeError, json.JSONDecodeError):
            self.send_error(400)
            return
        with self.server.state_lock:
            self.server.calls += 1
        objective = state["objective"]
        if objective == "hold for cancellation":
            self.server.in_flight.set()
            self.server.unblock.wait(timeout=8)
        if objective == "unauthorized tool proposal":
            action = {"action": "unsupported_test_action"}
        elif not state["excerpts"]:
            candidates = state["catalog_by_id"]
            chosen = candidates.index("source.txt")
            action = {"action": "read", "id": chosen}
        else:
            assert SOURCE_TEXT in state["excerpts"][0]["text"]
            action = {"action": "draft", "text": DRAFT_TEXT}
        encoded = json.dumps({
            "choices": [{"message": {"content": json.dumps(action)}}],
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        try:
            self.wfile.write(encoded)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, _format, *_args):
        return


@contextlib.contextmanager
def fixture():
    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 11434), Provider)
    except OSError as error:
        raise RuntimeError("fixture requires an unused loopback port 11434") from error
    with server:
        server.calls = 0
        server.state_lock = threading.Lock()
        server.in_flight = threading.Event()
        server.unblock = threading.Event()
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            yield server
        finally:
            server.unblock.set()
            server.shutdown()
            worker.join(timeout=5)


def request(path, method, params):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(8)
        client.connect(str(path))
        data = {"v": 1, "id": "delta-verification", "method": method, "params": params}
        client.sendall(json.dumps(data).encode() + b"\n")
        with client.makefile("rb") as stream:
            reply = stream.readline(FRAME_LIMIT + 1)
    if not reply.endswith(b"\n") or len(reply) > FRAME_LIMIT:
        raise RuntimeError("daemon reply violated v1 framing")
    frame = json.loads(reply)
    if frame.get("v") != 1 or frame.get("id") != data["id"]:
        raise RuntimeError("daemon reply did not preserve v1 request identity")
    return frame


def succeeds(socket_path, method, **params):
    response = request(socket_path, method, params)
    if "result" not in response:
        raise RuntimeError(f"{method} failed: {response.get('error', {}).get('code')}")
    return response["result"]


def denies(socket_path, method, code=None, **params):
    response = request(socket_path, method, params)
    error = response.get("error")
    if error is None or (code is not None and error.get("code") != code):
        raise RuntimeError(f"{method}: expected error {code}, got {response.get('error', {}).get('code')}")
    return error.get("code")


def until(condition, explanation, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if result := condition():
            return result
        time.sleep(0.04)
    raise RuntimeError(f"timeout waiting for {explanation}")


def await_state(path, method, run_id, expected):
    def poll():
        status = succeeds(path, method, id=run_id)
        if status["state"] == expected:
            return status
        if status["state"] not in {"queued", "running"}:
            raise RuntimeError(f"{method}: expected {expected}, got {status['state']}")
        return None

    return until(poll, f"{method} {expected}")


@contextlib.contextmanager
def daemon(binary, env, socket_path, log_path):
    with log_path.open("ab") as log:
        process = subprocess.Popen(
            [binary], env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
        )
        try:
            def alive():
                if process.poll() is not None:
                    raise RuntimeError(f"daemon exited with status {process.returncode}")
                try:
                    return succeeds(socket_path, "system.ping")
                except (FileNotFoundError, ConnectionRefusedError):
                    return None

            until(alive, "daemon")
            yield
        finally:
            process.terminate()
            try:
                process.wait(timeout=6)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=6)


def preflight(path, checks, project):
    if stat.S_IMODE(path.stat().st_mode) != 0o600 or stat.S_IMODE(path.parent.stat().st_mode) != 0o700:
        raise RuntimeError("control socket modes differ from Genesis v1")
    expected = {"system.ping", "workflow.submit", "files.read", "agents.start", "agents.approve"}
    methods = set(succeeds(path, "capability.list")["methods"])
    if not expected <= methods:
        raise RuntimeError(f"capability registration missing: {sorted(expected - methods)}")
    checks.pass_check("v1_socket_modes_and_capabilities", capability_count=len(methods))

    fake_identity = {"origin": "agent", "subject": "external"}
    denies(path, "files.read", code="invalid_params", path="source.txt", **fake_identity)
    denies(path, "files.read", path="../outside.txt")
    denies(path, "files.read", path=str(project.parent / "outside.txt"))
    denies(path, "files.read", path="outside-link.txt")
    denies(path, "files.read", path="outside-hardlink.txt")
    source = succeeds(path, "files.read", path="source.txt")
    if source.get("text") != SOURCE_TEXT:
        raise RuntimeError("authorized scoped read returned unexpected fixture data")
    checks.pass_check("scope_and_identity_are_server_owned")

    unauthorized = {"method": "agents.approve", "params": {"id": 1, "proposal": "0" * 64}}
    denies(path, "workflow.submit", steps=[unauthorized])
    checks.pass_check("workflow_cannot_approve_agent_effects")


def draft(path, output, objective="read the verification source"):
    run_id = succeeds(path, "agents.start", objective=objective, output=output)["id"]
    return run_id, await_state(path, "agents.status", run_id, "awaiting_approval")


def approve(path, run_id, ready):
    return succeeds(path, "agents.approve", id=run_id, proposal=ready["draft"]["proposal"])


def verify_effects(path, project, checks):
    output = project / "verified.md"
    run_id, ready = draft(path, output.name)
    if output.exists():
        raise RuntimeError("draft published an artifact before approval")
    denies(path, "agents.approve", code="denied", id=run_id, proposal="0" * 64)
    if output.exists():
        raise RuntimeError("invalid review token published an artifact")
    result = approve(path, run_id, ready)
    after = output.read_text(encoding="utf-8")
    if result["state"] != "succeeded" or after != ready["draft"]["text"] or after != DRAFT_TEXT:
        raise RuntimeError("approved effect did not match reviewed content")
    artifact_sha256 = hashlib.sha256(after.encode()).hexdigest()
    receipt = result["receipt"]
    if receipt != {"path": output.name, "version": artifact_sha256, "bytes": len(after.encode())}:
        raise RuntimeError("artifact receipt does not identify the observed file")
    denies(path, "agents.approve", id=run_id, proposal=ready["draft"]["proposal"])
    checks.pass_check("exact_approval_is_required_and_cannot_replay",
                      artifact_sha256=artifact_sha256)

    run_id, ready = draft(path, "stale.md")
    source = project / "source.txt"
    source.write_text(SOURCE_TEXT + " Edited during review.", encoding="utf-8")
    denies(path, "agents.approve", code="source_changed", id=run_id,
           proposal=ready["draft"]["proposal"])
    if (project / "stale.md").exists():
        raise RuntimeError("stale draft was published")
    source.write_text(SOURCE_TEXT, encoding="utf-8")
    checks.pass_check("changed_source_blocks_approval")

    run_id, ready = draft(path, "collision.md")
    collision = project / "collision.md"
    collision.write_text("Human-authored artifact.", encoding="utf-8")
    denies(path, "agents.approve", code="destination_exists", id=run_id,
           proposal=ready["draft"]["proposal"])
    if collision.read_text(encoding="utf-8") != "Human-authored artifact.":
        raise RuntimeError("existing file was modified")
    checks.pass_check("existing_destination_is_preserved")

    run_id, ready = draft(path, "revoked.md")
    succeeds(path, "permissions.revoke", id=run_id)
    denies(path, "agents.approve", id=run_id, proposal=ready["draft"]["proposal"])
    if (project / "revoked.md").exists():
        raise RuntimeError("revoked draft was published")
    checks.pass_check("revocation_blocks_effect")


def verify_cancel_and_rejection(path, project, provider, checks):
    stopped = succeeds(path, "agents.start", objective="hold for cancellation", output="cancelled.md")
    try:
        if not provider.in_flight.wait(timeout=6):
            raise RuntimeError("cancellation test never reached provider")
        succeeds(path, "agents.cancel", id=stopped["id"])
    finally:
        provider.unblock.set()
    await_state(path, "agents.status", stopped["id"], "cancelled")
    if (project / "cancelled.md").exists():
        raise RuntimeError("cancelled run produced an artifact")
    checks.pass_check("in_flight_cancellation_observed")

    quarantined = succeeds(path, "agents.start", objective="unauthorized tool proposal", output="denied.md")
    await_state(path, "agents.status", quarantined["id"], "failed")
    if (project / "denied.md").exists():
        raise RuntimeError("unapproved tool proposal produced an artifact")
    checks.pass_check("unknown_proposals_fail_closed")


def verify_plugin(path, manifest_path, checks):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    plugin = "org.neinos.qa.independent-normalizer"
    manifest.update(id=plugin, publisher="Synthetic QA", provenance="Local verification fixture")
    installed = succeeds(path, "plugins.install", manifest=manifest)
    if installed["id"] != plugin or installed["state"] != "inactive":
        raise RuntimeError("fresh plugin did not start inactive")
    call = {"id": plugin, "text": "  A   synthetic \n statement. "}
    denies(path, "plugins.invoke", code="plugin_inactive", **call)
    denies(path, "plugins.activate", code="invalid_params", id=plugin, origin="plugin")
    succeeds(path, "plugins.activate", id=plugin)
    denied_workflow = {"method": "plugins.invoke", "params": call}
    denies(path, "workflow.submit", steps=[denied_workflow])
    transformed = succeeds(path, "plugins.invoke", **call)["output"]
    if transformed != {"kind": "text", "text": "A synthetic statement."}:
        raise RuntimeError("plugin IPC did not return the expected transform")
    succeeds(path, "plugins.revoke", id=plugin)
    denies(path, "plugins.invoke", code="plugin_revoked", **call)
    denies(path, "plugins.activate", code="plugin_revoked", id=plugin)
    succeeds(path, "plugins.remove", id=plugin)
    denies(path, "plugins.invoke", code="plugin_not_installed", **call)
    listed = succeeds(path, "plugins.list")["plugins"]
    if any(entry["id"] == plugin for entry in listed):
        raise RuntimeError("plugin remained discoverable after removal")
    checks.pass_check("plugin_lifecycle_and_invocation_are_brokered")


def run(binary, output, plugin_manifest):
    output.mkdir(parents=True, exist_ok=True)
    verification = Verification()
    with tempfile.TemporaryDirectory(prefix="neinos-delta-verify-") as directory, fixture() as provider:
        root = Path(directory)
        project = root / "project"
        project.mkdir(mode=0o700)
        (project / "source.txt").write_text(SOURCE_TEXT, encoding="utf-8")
        outside = root / "outside.txt"
        outside.write_text("This file is intentionally outside scope.", encoding="utf-8")
        (project / "outside-link.txt").symlink_to(outside)
        os.link(outside, project / "outside-hardlink.txt")

        data = root / "data"
        path = root / "neinos/core.sock"
        env = {name: value for name, value in os.environ.items() if not name.startswith("NEINOS_")}
        env.update(
            XDG_RUNTIME_DIR=directory, XDG_DATA_HOME=str(data),
            NEINOS_PROJECT_ROOT=str(project), NEINOS_INDEX_ROOTS=str(project),
            NEINOS_INFERENCE_MODE="local", NEINOS_MODEL=FIXTURE_MODEL,
        )
        log = output / "daemon.log"
        with daemon(binary, env, path, log):
            preflight(path, verification, project)
            if plugin_manifest is not None:
                verify_plugin(path, plugin_manifest, verification)
            verify_effects(path, project, verification)
            verify_cancel_and_rejection(path, project, provider, verification)
            original = succeeds(path, "workflow.submit", steps=[{
                "method": "system.ping", "params": {},
            }])
            await_state(path, "workflow.status", original["id"], "succeeded")
            interrupted_id, pending = draft(path, "interrupted.md")

        with daemon(binary, env, path, log):
            await_state(path, "agents.status", interrupted_id, "interrupted")
            denies(path, "agents.approve", id=interrupted_id, proposal=pending["draft"]["proposal"])
            if (project / "interrupted.md").exists():
                raise RuntimeError("service restart published a stale draft")
            verification.pass_check("restart_drops_review_authority")

            calls_before = provider.calls
            await_state(path, "workflow.status", original["id"], "succeeded")
            replay = succeeds(path, "workflow.replay", id=original["id"])
            await_state(path, "workflow.status", replay["id"], "succeeded")
            if provider.calls != calls_before:
                raise RuntimeError("deterministic replay called a model")
            verification.pass_check("workflow_survives_restart_and_replays_without_model")

        with daemon(binary, dict(env, NEINOS_INFERENCE_MODE="disabled"), path, log):
            before = provider.calls
            denies(path, "agents.start", code="inference_unavailable",
                   objective="read the verification source", output="offline.md")
            if provider.calls != before or (project / "offline.md").exists():
                raise RuntimeError("disabled inference requested a provider or created an artifact")
            verification.pass_check("offline_runtime_denies_model_tasks_cleanly")

        with binary.open("rb") as stream:
            binary_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
        evidence = {
            "fixture": "scripted loopback model, no real inference",
            "os_release": Path("/etc/os-release").read_text(),
            "architecture": os.uname().machine,
            "kernel": os.uname().release,
            "binary_sha256": binary_sha256,
            "fixture_model_calls": provider.calls,
            "checks": verification.items,
        }
        (output / "runtime-checks.json").write_text(json.dumps(evidence, indent=2) + "\n")
        print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--plugin-manifest", type=Path,
                        help="also check brokered plugin IPC using a normalizer manifest")
    arguments = parser.parse_args()
    run(arguments.binary.resolve(strict=True), arguments.output.resolve(), arguments.plugin_manifest)
