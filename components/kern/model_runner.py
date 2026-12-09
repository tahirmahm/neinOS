"""Private Linux exec trampoline. Stays out of the multi-threaded UI's fork hooks."""

import ctypes
import os
import signal
import sys


def main():
    parent = int(sys.argv[1])
    libc = ctypes.CDLL(None, use_errno=True)
    # PR_SET_PDEATHSIG. Check parent identity after prctl to cover a death before registration.
    if libc.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent:
        return 1
    # PR_SET_NO_NEW_PRIVS. Keep the inference child at the privilege level of its caller.
    if libc.prctl(38, 1, 0, 0, 0) != 0:
        return 1
    os.nice(5)
    os.execv(sys.argv[2], sys.argv[2:])


if __name__ == "__main__":
    sys.exit(main())
