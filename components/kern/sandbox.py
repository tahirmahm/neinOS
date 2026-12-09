"""Run a SIS graph in a fresh, resource-limited Linux worker.

The desktop process, interpreter and installed worker/engine are trusted. The
child receives only two protocol pipes and /dev/null as stderr. No application
state, model or display socket is needed. The worker installs its syscall
filter before reading its first byte of input.
"""

import json
import os
from pathlib import Path
import selectors
import subprocess
import time


REQUEST_BYTES = 1024 * 1024
RESPONSE_BYTES = 512 * 1024
WALL_SECONDS = 8.0
_PYTHON = "/usr/bin/python3"
_WORKER = Path(__file__).resolve().with_name("_kern_worker.py")


def _encode_request(program, values):
    encoder = json.JSONEncoder(allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    request = bytearray()
    try:
        for token in encoder.iterencode({"program": program, "values": values}):
            remaining = REQUEST_BYTES - len(request)
            if len(token) > remaining:
                raise ValueError("KERN evaluator request exceeds its size limit")
            data = token.encode("utf-8")
            if len(data) > remaining:
                raise ValueError("KERN evaluator request exceeds its size limit")
            request.extend(data)
    except (TypeError, RecursionError, UnicodeError) as exc:
        raise ValueError("KERN evaluator requires a JSON program and inputs") from exc
    return request


def _remaining(deadline):
    delay = deadline - time.monotonic()
    if delay <= 0:
        raise ValueError("KERN evaluator timed out")
    return delay


def _exchange(process, request, deadline):
    result = bytearray()
    sent = 0
    with selectors.DefaultSelector() as selector:
        for stream, event in ((process.stdin, selectors.EVENT_WRITE),
                              (process.stdout, selectors.EVENT_READ)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, event)
        while selector.get_map():
            for key, _ in selector.select(_remaining(deadline)):
                if key.fileobj is process.stdin:
                    try:
                        sent += os.write(key.fd, request[sent:sent + 4096])
                    except BrokenPipeError:
                        sent = len(request)
                    if sent == len(request):
                        selector.unregister(key.fileobj)
                        key.fileobj.close()
                else:
                    data = os.read(key.fd, min(65536, RESPONSE_BYTES + 1 - len(result)))
                    if not data:
                        selector.unregister(key.fileobj)
                    result.extend(data)
                    if len(result) > RESPONSE_BYTES:
                        raise ValueError("KERN evaluator response exceeds its size limit")
    if process.wait(timeout=_remaining(deadline)) != 0:
        raise ValueError("KERN evaluator failed to start or complete in isolation")
    return result


def run(program, values):
    """Return all calculated outputs or raise ValueError without a fallback."""
    request = _encode_request(program, values)
    deadline = time.monotonic() + WALL_SECONDS
    try:
        with subprocess.Popen(
            [_PYTHON, "-I", "-B", "-S", str(_WORKER)],
            cwd="/", env={}, close_fds=True, start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            bufsize=0,
        ) as process:
            try:
                result = _exchange(process, request, deadline)
            finally:
                if process.poll() is None:
                    process.kill()
    except subprocess.TimeoutExpired as exc:
        raise ValueError("KERN evaluator timed out") from exc
    except OSError as exc:
        raise ValueError("KERN evaluator is unavailable") from exc

    try:
        reply = json.loads(result.decode("utf-8"))
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError("KERN evaluator returned an invalid response") from exc
    if isinstance(reply, dict):
        if set(reply) == {"results"} and isinstance(reply["results"], dict):
            return reply["results"]
        if set(reply) == {"error"} and isinstance(reply["error"], str):
            raise ValueError(reply["error"])
    raise ValueError("KERN evaluator returned an invalid response")
