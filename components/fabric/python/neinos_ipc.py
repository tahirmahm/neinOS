"""Small Linux client for trusted local neinOS v1 IPC clients."""

import json
import os
from pathlib import Path
import socket
import struct
import uuid


MAX_FRAME = 64 * 1024
_PEER_CREDENTIALS = struct.Struct("=iII")


class RequestError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def call(method, params, timeout=65):
    """Call a method through the current desktop account's Unix socket."""
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    if not runtime.is_absolute():
        raise ValueError("XDG_RUNTIME_DIR must be absolute")
    request_id = str(uuid.uuid4())
    request = json.dumps(
        {"v": 1, "id": request_id, "method": method, "params": params},
        ensure_ascii=False,
        allow_nan=False,
    ).encode() + b"\n"
    if len(request) > MAX_FRAME:
        raise ValueError("IPC request is too large")
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(timeout)
        connection.connect(str(runtime / "neinos/core.sock"))
        peer = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, _PEER_CREDENTIALS.size)
        _, uid, _ = _PEER_CREDENTIALS.unpack(peer)
        if uid != os.geteuid():
            raise PermissionError("neinOS socket belongs to a different account")
        connection.sendall(request)
        with connection.makefile("rb") as stream:
            reply = stream.readline(MAX_FRAME + 1)
    if len(reply) > MAX_FRAME or not reply.endswith(b"\n"):
        raise ValueError("Invalid IPC response frame")
    response = json.loads(reply)
    if (
        not isinstance(response, dict)
        or response.get("v") != 1
        or response.get("id") != request_id
        or ("result" in response) == ("error" in response)
    ):
        raise ValueError("Response does not match the IPC request")
    if "error" in response:
        error = response["error"]
        if not isinstance(error, dict) or not all(
            isinstance(error.get(field), str) for field in ("code", "message")
        ):
            raise ValueError("Malformed IPC error")
        raise RequestError(error["code"], error["message"])
    return response["result"]
