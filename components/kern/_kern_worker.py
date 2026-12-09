"""Private one-shot worker. Start only via sandbox.run in the trusted parent."""

import ctypes
import errno
import json
import mmap
import os
from pathlib import Path
import resource
import sys


class _Comparison(ctypes.Structure):
    # libseccomp's struct scmp_arg_cmp from <seccomp.h>.
    _fields_ = [("arg", ctypes.c_uint), ("op", ctypes.c_int),
                ("datum_a", ctypes.c_uint64), ("datum_b", ctypes.c_uint64)]


def _lock_down():
    if sys.platform != "linux" or os.uname().machine not in ("aarch64", "x86_64"):
        raise RuntimeError("unsupported Linux architecture")

    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    libc.prctl.restype = ctypes.c_int
    PR_SET_DUMPABLE, PR_SET_NO_NEW_PRIVS = 4, 38
    if libc.prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0:
        raise RuntimeError("could not disable process inspection")
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise RuntimeError("could not disable privilege acquisition")

    sec = ctypes.CDLL("libseccomp.so.2")
    sec.seccomp_init.argtypes = [ctypes.c_uint32]
    sec.seccomp_init.restype = ctypes.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    sec.seccomp_syscall_resolve_name.restype = ctypes.c_int
    sec.seccomp_rule_add_array.argtypes = [
        ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint,
        ctypes.POINTER(_Comparison),
    ]
    sec.seccomp_rule_add_array.restype = ctypes.c_int
    sec.seccomp_load.argtypes = [ctypes.c_void_p]
    sec.seccomp_load.restype = ctypes.c_int
    sec.seccomp_release.argtypes = [ctypes.c_void_p]
    sec.seccomp_release.restype = None

    # Respect tighter inherited limits. Set both limits so the child cannot
    # increase the budget. The maximum descriptor number is fixed before input.
    for kind, cap in (
        (resource.RLIMIT_CPU, 3), (resource.RLIMIT_AS, 128 * 1024 * 1024),
        (resource.RLIMIT_STACK, 8 * 1024 * 1024), (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_FSIZE, 0), (resource.RLIMIT_NPROC, 0),
        (resource.RLIMIT_NOFILE, 3),
    ):
        soft, hard = resource.getrlimit(kind)
        limit = min(x for x in (soft, hard, cap) if x != resource.RLIM_INFINITY)
        resource.setrlimit(kind, (limit, limit))

    allow = 0x7fff0000       # SCMP_ACT_ALLOW
    deny = 0x00050000 | errno.EPERM  # SCMP_ACT_ERRNO(EPERM)
    eq, masked_eq = 4, 7     # SCMP_CMP_EQ and SCMP_CMP_MASKED_EQ
    context = sec.seccomp_init(deny)
    if not context:
        raise RuntimeError("could not allocate syscall filter")
    try:
        # Permit anonymous private data pages. Restrict mappings to non-
        # executable protection flags. No file-backed maps or mprotect.
        protection_mask = (~(mmap.PROT_READ | mmap.PROT_WRITE)) & 0xffffffffffffffff
        allowed = {
            "read": [_Comparison(0, eq, 0, 0)],
            "write": [_Comparison(0, eq, 1, 0)],
            "mmap": [_Comparison(2, masked_eq, protection_mask, 0),
                     _Comparison(3, eq, mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS, 0)],
            "munmap": [], "brk": [], "exit": [], "exit_group": [],
        }
        for name, checks in allowed.items():
            number = sec.seccomp_syscall_resolve_name(name.encode("ascii"))
            comparisons = (_Comparison * len(checks))(*checks)
            if number < 0 or sec.seccomp_rule_add_array(
                context, allow, number, len(checks), comparisons
            ) != 0:
                raise RuntimeError("could not build syscall filter")
        if sec.seccomp_load(context) != 0:
            raise RuntimeError("could not apply syscall filter")
    finally:
        sec.seccomp_release(context)


def _serve(evaluate, request_limit, response_limit):
    request = bytearray()
    while True:
        chunk = os.read(0, min(65536, request_limit + 1 - len(request)))
        if not chunk:
            break
        request.extend(chunk)
        if len(request) > request_limit:
            raise ValueError("oversized request")
    try:
        body = json.loads(request.decode("utf-8"))
        results = evaluate(body["program"], body["values"])
        response = {"results": results}
    except ValueError as exc:
        response = {"error": str(exc)[:256] or "Invalid KERN program or inputs"}
    data = json.dumps(response, allow_nan=False, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    if len(data) > response_limit:
        raise ValueError("oversized response")
    remaining = memoryview(data)
    while remaining:
        remaining = remaining[os.write(1, remaining):]


def main():
    # Isolated Python omits the script directory as well as environment and
    # user site paths. Append only the directory of the installed trusted code.
    sys.path.append(str(Path(__file__).resolve().parent))
    from engine import evaluate
    from sandbox import REQUEST_BYTES, RESPONSE_BYTES

    _lock_down()
    _serve(evaluate, REQUEST_BYTES, RESPONSE_BYTES)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        # Initialization failure or unexpected runtime fault. Exit without
        # returning a partial result or writing a sensitive traceback.
        os._exit(1)
    os._exit(0)
