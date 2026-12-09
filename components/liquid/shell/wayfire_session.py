"""Start the optical Wayland session and recover to labwc on failed initialization."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from wayfire_identity import PRIVATE, verified_refraction

STARTUP_SECONDS = 90


def record_startup(message):
    print(f"neinos-session: {message}", file=sys.stderr, flush=True)
    state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "neinos-shell"
    try:
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
        log = state / "session.log"
        if log.exists() and log.stat().st_size > 64 * 1024:
            log.replace(state / "session.previous.log")
        fd = os.open(log, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as stream:
            stream.write(time.strftime("%Y-%m-%dT%H:%M:%SZ ", time.gmtime()) + message + "\n")
    except OSError:
        pass


def unavailable_reason(settings):
    if os.getenv("NEINOS_DESKTOP_BACKEND") == "labwc":
        return "labwc explicitly requested"
    if os.getenv("WLR_RENDERER") == "pixman":
        return "software renderer explicitly requested"
    if settings.get("appearance") == "Solid":
        return "Solid appearance requested"
    if not os.getenv("XDG_RUNTIME_DIR"):
        return "private session runtime directory unavailable"
    if not shutil.which("wayfire"):
        return "Wayfire executable unavailable"
    if not any(os.access(node, os.R_OK | os.W_OK) for node in Path("/dev/dri").glob("renderD*")):
        return "no accessible DRM render node"
    return ""


def run(settings, config):
    reason = unavailable_reason(settings)
    if reason:
        record_startup(f"Starting labwc: {reason}.")
        return None

    with tempfile.TemporaryDirectory(prefix="neinos-wayfire-", dir=os.environ["XDG_RUNTIME_DIR"]) as private:
        ready = Path(private) / "ready"
        failed = Path(private) / "failed"
        env = dict(os.environ, NEINOS_COMPOSITOR="wayfire", NEINOS_WAYFIRE_READY=str(ready),
                   _WAYFIRE_SOCKET=str(Path(private) / "ipc.sock"))
        env.pop("NEINOS_MANAGED_LABWC", None)
        decoration = Path("/usr/lib/neinos/wayfire/decoration/libdecoration.so")
        if decoration.is_file():
            paths = [str(decoration.parent)]
            if env.get("WAYFIRE_PLUGIN_PATH"):
                paths.append(env["WAYFIRE_PLUGIN_PATH"])
            env["WAYFIRE_PLUGIN_PATH"] = ":".join(paths)
            env["NEINOS_SERVER_CONTROLS"] = "1"
        if verified_refraction():
            prior = env.get("LD_LIBRARY_PATH")
            env["LD_LIBRARY_PATH"] = str(PRIVATE.parent) + (":" + prior if prior else "")
        record_startup("Starting Wayfire with the KERN optical session configuration.")
        try:
            process = subprocess.Popen(["wayfire", "-c", str(config)], env=env, start_new_session=True)
        except OSError as error:
            record_startup(f"Wayfire launch failed ({error}). Starting labwc.")
            return None
        stopping = False

        def stop(_signal=None, _frame=None):
            nonlocal stopping
            stopping = True
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass

        previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGTERM, signal.SIGINT)}
        try:
            deadline = time.monotonic() + STARTUP_SECONDS
            while process.poll() is None and not ready.is_file() and not failed.exists() and time.monotonic() < deadline and not stopping:
                time.sleep(0.10)
            if ready.is_file() and not stopping:
                record_startup("Wayfire mapped the native panel and dock.")
                status = process.wait()
                if status == 0 or stopping:
                    record_startup(f"Wayfire session closed ({status}).")
                    return status if status >= 0 else 128 - status
            if stopping:
                return 0
            reason = f"exit status {process.returncode}" if process.poll() is not None else "native shell readiness timed out"
            if failed.exists():
                reason = "native panel exited during initialization"
            record_startup(f"Wayfire failed ({reason}). Starting labwc recovery.")
        finally:
            if process.poll() is None:
                stop()
                try:
                    process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
            for sig, old in previous.items():
                signal.signal(sig, old)
    return None
