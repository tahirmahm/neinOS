#!/usr/bin/env python3
"""Measure a fresh neinOS daemon and Linux idle usage with a fixed workload."""
import argparse
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import socket
import statistics
import subprocess
import tempfile
import time


DOCUMENTS = 32
POLL_SECONDS = 0.002
TIMEOUT_SECONDS = 15


def linux_stats():
    with open("/proc/stat") as source:
        ticks = [int(value) for value in source.readline().split()[1:9]]
    with open("/proc/meminfo") as source:
        memory = {
            name: int(values.split()[0])
            for name, values in (line.split(":", 1) for line in source)
        }
    return sum(ticks), sum(ticks[3:5]), memory["MemTotal"] - memory["MemAvailable"]


def process_ticks(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return int(fields[11]) + int(fields[12])


def process_memory(pid):
    with open(f"/proc/{pid}/smaps_rollup") as source:
        return {
            name.lower() + "_kib": int(values.split()[0])
            for name, values in (line.split(":", 1) for line in source if ":" in line)
            if name in {"Rss", "Pss"}
        }


def idle(seconds, pid=None):
    if pid is not None:
        daemon_before = process_ticks(pid)
    before = linux_stats()
    start = time.perf_counter()
    time.sleep(seconds)
    elapsed = time.perf_counter() - start
    after = linux_stats()
    total = after[0] - before[0]
    idle_ticks = after[1] - before[1]
    result = {
        "elapsed_seconds": elapsed,
        "system_busy_pct": 100 * (total - idle_ticks) / total,
        "system_memory_used_kib": {"start": before[2], "end": after[2]},
    }
    if pid is not None:
        cpu_seconds = (process_ticks(pid) - daemon_before) / os.sysconf("SC_CLK_TCK")
        result["daemon_single_core_cpu_pct"] = 100 * cpu_seconds / elapsed
        result["daemon_memory"] = process_memory(pid)
    return result


def request(path, method, params):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(2)
        client.connect(str(path))
        message = {"v": 1, "id": "benchmark", "method": method, "params": params}
        client.sendall(json.dumps(message).encode() + b"\n")
        with client.makefile("rb") as stream:
            reply = stream.readline(65537)
    if len(reply) > 65536 or not reply.endswith(b"\n"):
        raise RuntimeError(f"invalid IPC frame for {method}")
    response = json.loads(reply)
    if response.get("id") != "benchmark" or response.get("v") != 1 or "result" not in response:
        raise RuntimeError(f"{method} failed: {response}")
    return response["result"]


def check_startup(process, path):
    stop = time.perf_counter() + TIMEOUT_SECONDS
    while time.perf_counter() < stop:
        if process.poll() is not None:
            raise RuntimeError(f"daemon exited with status {process.returncode}")
        try:
            if request(path, "system.ping", {}).get("status") == "ok":
                return
        except (FileNotFoundError, ConnectionRefusedError):
            pass
        time.sleep(POLL_SECONDS)
    raise TimeoutError("daemon did not respond")


@contextlib.contextmanager
def daemon(binary):
    with tempfile.TemporaryDirectory(prefix="neinos-bench-", dir="/tmp") as scratch:
        root = Path(scratch)
        test_data = root / "synthetic"
        test_data.mkdir()
        for index in range(DOCUMENTS):
            document = test_data / f"document-{index:02}.txt"
            document.write_text(f"Document {index}\n" + "Genesis glacier benchmark.\n" * 24)
            document.chmod(0o400)

        env = {
            "PATH": os.defpath,
            "HOME": str(root),
            "LANG": "C.UTF-8",
            "XDG_RUNTIME_DIR": str(root),
            "XDG_DATA_HOME": str(root / "state"),
            "NEINOS_INDEX_ROOTS": str(test_data),
            "NEINOS_INFERENCE_MODE": "disabled",
        }
        path = root / "neinos/core.sock"
        start = time.perf_counter_ns()
        process = subprocess.Popen([binary], env=env, stdout=subprocess.DEVNULL)
        try:
            check_startup(process, path)
            elapsed_ms = (time.perf_counter_ns() - start) / 1e6
            yield process, path, elapsed_ms
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def task_elapsed(path):
    start = time.perf_counter_ns()
    task = request(path, "workflow.submit", {"steps": [
        {"method": "system.ping", "params": {}},
        {"method": "memory.search", "params": {"query": "glacier", "limit": 1}},
    ]})
    stop = time.perf_counter() + TIMEOUT_SECONDS
    while time.perf_counter() < stop:
        reply = request(path, "workflow.status", {"id": task["id"]})
        if reply["state"] == "succeeded":
            return (time.perf_counter_ns() - start) / 1e6
        if reply["state"] not in {"queued", "running"}:
            raise RuntimeError(f"workflow did not succeed: {reply}")
        time.sleep(POLL_SECONDS)
    raise TimeoutError("workflow did not complete")


def summary(values):
    ordered = sorted(values)
    return {
        "count": len(ordered),
        "median_ms": statistics.median(ordered),
        "p95_ms": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }


def daemon_metrics(args):
    with open(args.daemon, "rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    startups = []
    for _ in range(args.startups - 1):
        with daemon(args.daemon) as (_, _, milliseconds):
            startups.append(milliseconds)
    with daemon(args.daemon) as (process, path, milliseconds):
        startups.append(milliseconds)
        time.sleep(args.settle_seconds)
        idle_sample = idle(args.idle_seconds, process.pid)
        for _ in range(50):
            request(path, "system.ping", {})
        pings = []
        for _ in range(args.pings):
            start = time.perf_counter_ns()
            request(path, "system.ping", {})
            pings.append((time.perf_counter_ns() - start) / 1e6)
        workflow = [task_elapsed(path) for _ in range(args.tasks)]
    return {
        "binary_sha256": digest,
        "fresh_daemon_ready": summary(startups),
        "idle": idle_sample,
        "ipc_ping": summary(pings),
        "workflow_submit_to_observed_success": summary(workflow),
        "synthetic_documents": DOCUMENTS,
        "startup_and_task_poll_ms": POLL_SECONDS * 1000,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--daemon", type=lambda value: Path(value).resolve(strict=True))
    mode.add_argument("--baseline", action="store_true", help="measure Linux idle usage without starting a daemon")
    parser.add_argument("--idle-seconds", type=float, default=10)
    parser.add_argument("--settle-seconds", type=float, default=5)
    parser.add_argument("--pings", type=int, default=1000)
    parser.add_argument("--tasks", type=int, default=20)
    parser.add_argument("--startups", type=int, default=5)
    args = parser.parse_args()
    if not math.isfinite(args.idle_seconds) or args.idle_seconds < 1:
        parser.error("--idle-seconds must be finite and at least 1")
    if not math.isfinite(args.settle_seconds) or args.settle_seconds < 0:
        parser.error("--settle-seconds must be finite and nonnegative")
    if min(args.pings, args.tasks, args.startups) < 1:
        parser.error("sample counts must be positive")

    release = platform.freedesktop_os_release()
    result = {
        "mode": "baseline" if args.baseline else "daemon",
        "machine": platform.machine(),
        "kernel": platform.release(),
        "os": release.get("PRETTY_NAME"),
        "online_cpus": os.cpu_count(),
        "settle_seconds": args.settle_seconds,
    }
    if args.baseline:
        time.sleep(args.settle_seconds)
        result["idle"] = idle(args.idle_seconds)
    else:
        result.update(daemon_metrics(args))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
