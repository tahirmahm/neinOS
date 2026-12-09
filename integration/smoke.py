#!/usr/bin/env python3
"""Exercise the integrated daemon through its real IPC socket."""
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time


def request(path, method, params):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(65)
        client.connect(str(path))
        data = {"v": 1, "id": "smoke", "method": method, "params": params}
        client.sendall(json.dumps(data).encode() + b"\n")
        with client.makefile("rb") as stream:
            reply = stream.readline(65537)
        assert len(reply) <= 65536, reply
        response = json.loads(reply)
        assert response["id"] == "smoke" and response["v"] == 1, response
        return response


def wait_for_daemon(path, process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError(f"daemon exited with {process.returncode}")
        try:
            if "result" in request(path, "system.ping", {}):
                return
        except (FileNotFoundError, ConnectionRefusedError):
            pass
        time.sleep(0.05)
    raise TimeoutError("daemon did not respond")


def run(command):
    with tempfile.TemporaryDirectory() as scratch:
        root = pathlib.Path(scratch)
        data = root / "data"
        library = root / "library"
        library.mkdir()
        (library / "test.txt").write_text("Genesis glaciers and mountains.")
        environment = dict(os.environ, XDG_RUNTIME_DIR=scratch,
                           XDG_DATA_HOME=str(data), NEINOS_INDEX_ROOTS=str(library))
        path = root / "neinos/core.sock"
        with subprocess.Popen(command, env=environment) as process:
            try:
                wait_for_daemon(path, process)
                assert path.stat().st_mode & 0o777 == 0o600
                assert path.parent.stat().st_mode & 0o777 == 0o700
                assert "result" in request(path, "system.ping", {})
                assert "result" in request(path, "capability.list", {})
                assert "error" in request(path, "shell.exec", {})
                assert "error" in request(path, "memory.search", {"query": "glaciers", "limit": 5, "extra": True})
                if os.environ.get("NEINOS_VERIFY_INFERENCE"):
                    reply = request(path, "inference.ask", {
                        "prompt": "Answer with only one word. What is the capital of France?"
                    })
                    assert "result" in reply and reply["result"]["text"].strip(), reply
                    print("PASS live local inference transport", repr(reply["result"]["text"]))
                response = request(path, "memory.search", {"query": "glaciers", "limit": 5})
                assert any(hit["path"].endswith("test.txt")
                           for hit in response["result"]["hits"]), response
                denied = request(path, "workflow.submit", {"steps": [
                    {"method": "app.launch", "params": {"app": "terminal"}}
                ]})
                assert "error" in denied, denied
                task = request(path, "workflow.submit", {"steps": [
                    {"method": "system.ping", "params": {}},
                    {"method": "memory.search", "params": {"query": "glaciers", "limit": 1}}
                ]})
                task_id = task["result"]["id"]
                for _ in range(100):
                    state = request(path, "workflow.status", {"id": task_id})["result"]
                    if state["state"] == "succeeded":
                        break
                    time.sleep(0.05)
                else:
                    raise AssertionError(state)
                assert "glaciers" not in json.dumps(state["logs"]), state
                print("PASS socket permissions, ping, registry, denial, FTS5, workflow execution")
            finally:
                process.terminate()
        with subprocess.Popen(command, env=environment) as process:
            try:
                wait_for_daemon(path, process)
                restored = request(path, "workflow.status", {"id": task_id})["result"]
                assert restored["state"] == "succeeded", restored
                replayed = request(path, "workflow.replay", {"id": task_id})
                assert replayed["result"]["id"] != task_id, replayed
                print("PASS workflow status survives daemon restart and can be replayed")
            finally:
                process.terminate()
        revoked = dict(environment, NEINOS_INDEX_ROOTS="", NEINOS_PROJECT_ROOT="")
        with subprocess.Popen(command, env=revoked) as process:
            try:
                wait_for_daemon(path, process)
                health = request(path, "system.health", {})["result"]
                assert health["status"] == "ok", health
                response = request(path, "memory.search", {"query": "glaciers", "limit": 5})
                assert response["result"]["hits"] == [], response
                assert request(path, "agents.list", {})["error"]["code"] == "method_unavailable"
                print("PASS clearing project scope removes access and keeps the daemon healthy")
            finally:
                process.terminate()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: smoke.py EXECUTABLE [ARG ...]")
    run(sys.argv[1:])
