"""Coalesce concurrent literal repairs through their ordinary committed registry results."""

import errno
import fcntl
import hashlib
import os
import stat
import struct
import time

import registry
import vektor


WAIT_SECONDS = 12.0


def _try_lock(fd, lock):
    try:
        # Linux x86-64 and AArch64 use command 37. Some Python builds omit the constant.
        fcntl.fcntl(fd, getattr(fcntl, "F_OFD_SETLK", 37), lock)
        return True
    except OSError as exc:
        if exc.errno not in (errno.EAGAIN, errno.EACCES):
            raise
        return False


class LiteralFlight:
    def __init__(self, path, connect):
        self.path = path
        self.connect = connect
        self.fd = None
        self.joined = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.fd is not None:
            os.close(self.fd)

    def _reserve(self, signatures):
        # Never open a duplicate descriptor on the SQLite inode. Closing it can
        # release this process's independent POSIX SQLite locks.
        platform = os.uname()
        if platform.sysname != "Linux" or platform.machine not in ("x86_64", "aarch64"):
            return False
        path_hash = hashlib.sha256(os.fsencode(self.path.name)).hexdigest()
        sidecar = self.path.with_name(".kern-flights-" + path_hash)
        try:
            self.fd = os.open(sidecar, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW
                              | os.O_NONBLOCK | os.O_CLOEXEC, 0o600)
            info = os.fstat(self.fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                return False
            # One zero-byte file per Store path. Linux can lock beyond EOF. A
            # range collision can delay another caller; only full SHA-256 keys
            # ever select a result. OFD lifetime covers threads and process death.
            offset = int(vektor.digest(sorted(set(signatures)))[:16], 16) >> 2
            lock = struct.pack("@hhqqi0q", fcntl.F_WRLCK, os.SEEK_SET, offset, 1, 0)
            if _try_lock(self.fd, lock):
                return False
            deadline = time.monotonic() + WAIT_SECONDS
            delay = 0.005
            while time.monotonic() < deadline:
                time.sleep(min(delay, max(0, deadline - time.monotonic())))
                if _try_lock(self.fd, lock):
                    return True
                delay = min(0.05, delay * 2)
        except OSError:
            # Unsupported lock/filesystem or inaccessible sidecar: ordinary
            # bounded evaluation and transactional publication remain available.
            pass
        return False

    def __call__(self, graph, values, names):
        keys = registry.signatures(graph, values)
        wanted = {name: keys[name] for name in names}
        with self.connect() as db:
            before = registry.lookup_results(db, graph, wanted)
        if len(before) == len(wanted):
            return before
        waited = self._reserve(wanted.values())
        # Re-read even on uncontended acquisition: a producer can commit
        # between the first lookup and this call. No DB lock is held waiting.
        with self.connect() as db:
            after = registry.lookup_results(db, graph, wanted)
        if waited:
            self.joined = [name for name in names if name in after and name not in before]
        return after
