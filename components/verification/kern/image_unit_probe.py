#!/usr/bin/env python3
"""Exercise the installed, optional Sprint III systemd user unit in a disposable guest."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

sys.path.insert(0, "/usr/share/neinos-sprint3/intelligence")
from model_setup import MODEL, MODEL_ALIAS, MODEL_SERVICE, MODEL_SHA, ModelSetup


UNIT = Path("/usr/lib/systemd/user/neinos-model.service")
MARKER = "/run/neinos-qa-absent-backend-marker"
RESULT = Path.home() / "qa-legacy-service.json"


def run(*arguments, check=True):
    return subprocess.run(arguments, text=True, capture_output=True, check=check, timeout=180)


def unit_state():
    fields = ("FragmentPath", "WorkingDirectory", "UnsetEnvironment", "MainPID", "ActiveState",
              "SubState", "Result", "NoNewPrivileges", "ExecMainStatus")
    output = run("systemctl", "--user", "show", MODEL_SERVICE, "--property=" + ",".join(fields))
    return dict(line.split("=", 1) for line in output.stdout.splitlines())


def bindings():
    output = run("ss", "-H", "-ltnp", "sport", "=", ":11434")
    return output.stdout.splitlines()


def save(report):
    temporary = RESULT.with_suffix(".tmp")
    temporary.write_text(json.dumps(report, indent=2) + "\n")
    temporary.replace(RESULT)


def main():
    media = Path(sys.argv[1]).resolve(strict=True)
    manager = ModelSetup()
    profile = {"boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
               "interfaces": sorted(path.name for path in Path("/sys/class/net").iterdir()),
               "memory": next(line for line in Path("/proc/meminfo").read_text().splitlines()
                              if line.startswith("MemTotal:")), "cpu_count": os.cpu_count()}
    report = {"guest": profile, "source_unit_sha256": hashlib.sha256(UNIT.read_bytes()).hexdigest(),
              "media": run("findmnt", "-n", "-o", "SOURCE,FSTYPE,OPTIONS", "--target", str(media)).stdout.strip(),
              "expected_model_sha256": MODEL_SHA, "events": [], "unit_before": unit_state()}
    started = time.monotonic()
    pid = None

    def record(event, **values):
        report["events"].append({"event": event, "seconds": round(time.monotonic() - started, 3), **values})
        save(report)

    try:
        if Path(MARKER).exists() or RESULT.exists():
            raise ValueError("This test requires a fresh disposable service guest")
        record("begin", packaged_model=MODEL, model_bytes=media.stat().st_size)
        manager.install(str(media), lambda _: None, threading.Event())
        record("manager-import", installed=manager.current()["installed"], bytes=manager.weights.stat().st_size)
        run("systemctl", "--user", "set-environment", "GGML_BACKEND_PATH=" + MARKER)
        inherited = run("systemd-run", "--user", "--pipe", "--wait", "--quiet", "/bin/sh", "-c",
                        'test "$GGML_BACKEND_PATH" = "$1"', "probe", MARKER, check=False)
        record("manager-marker", inherited_by_control_service=inherited.returncode == 0)
        if inherited.returncode:
            raise RuntimeError("The harmless manager marker was not visible to the control unit")
        try:
            manager.start_managed()
            record("manager-start", ready=True)
        except Exception as error:
            record("manager-start", ready=False, error=str(error))

        state = unit_state()
        deadline = time.monotonic() + 180
        while not int(state["MainPID"]) and state["ActiveState"] == "activating" and time.monotonic() < deadline:
            time.sleep(2)
            state = unit_state()
        pid = int(state["MainPID"])
        record("unit-after-start", state=state)
        if not pid:
            raise RuntimeError("No main process to inspect after the managed start")
        proc = Path("/proc") / str(pid)
        # Inspect only the requested key. No environment contents are written to the report.
        env_present = any(key.partition(b"=")[0] == b"GGML_BACKEND_PATH"
                          for key in (proc / "environ").read_bytes().split(b"\0"))
        record("live-process", pid=pid, cwd=os.readlink(proc / "cwd"), exe=os.readlink(proc / "exe"),
               backend_env_present=env_present, unit_cgroup=(proc / "cgroup").read_text().splitlines(),
               no_new_privs=next(line for line in (proc / "status").read_text().splitlines()
                                 if line.startswith("NoNewPrivs:")))
        # The installed check calls GET /v1/models on its fixed loopback endpoint.
        for _ in range(90):
            try:
                manager.test_provider(MODEL_ALIAS)
                record("provider-ready", alias=MODEL_ALIAS, listeners=bindings())
                break
            except Exception:
                time.sleep(1)
        else:
            record("provider-unavailable", listeners=bindings())
    except Exception as error:
        record("failure", error=f"{type(error).__name__}: {error}")
    finally:
        stopped = run("systemctl", "--user", "stop", MODEL_SERVICE, check=False)
        run("systemctl", "--user", "unset-environment", "GGML_BACKEND_PATH", check=False)
        record("stopped", stop_returncode=stopped.returncode, state=unit_state(),
               pid_still_present=bool(pid and (Path("/proc") / str(pid)).exists()), listeners=bindings())


if __name__ == "__main__":
    main()
