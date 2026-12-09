"""Private credentials and a bounded HTTPS transport for an explicitly selected provider."""

from contextlib import contextmanager
import http.client
import json
import os
from pathlib import Path
import secrets
import ssl
import stat
import subprocess
import sys
import time
from urllib.parse import urlsplit

REMOTE = "remote"
MAX_RESPONSE = 65536
MAX_SECONDS = 90
PRIVATE_FILE = "remote-provider.json"


class RemoteError(RuntimeError):
    """Provider error safe to display. Never include request headers or provider response text."""


def checked(endpoint, model, token):
    if (type(endpoint) is not str or len(endpoint) > 2048 or not endpoint.isascii()
            or any(ord(char) <= 32 or ord(char) == 127 for char in endpoint)
            or any(char in endpoint for char in "\\?#")):
        raise RemoteError("Enter the full HTTPS chat completions URL without credentials, query or fragment.")
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError:
        raise RemoteError("The HTTPS endpoint is invalid.") from None
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.password is not None or not parts.path.startswith("/") or port == 0):
        raise RemoteError("Enter the full HTTPS chat completions URL without credentials, query or fragment.")
    for value, maximum, optional in ((model, 200, False), (token, 4096, True)):
        if (type(value) is not str or len(value) > maximum or (not optional and not value)
                or any(not 33 <= ord(char) <= 126 for char in value)):
            raise RemoteError("Enter a model name and optional bearer token using visible ASCII characters.")
    return {"endpoint": endpoint, "model": model, "token": token}


@contextmanager
def config_directory(home, create=False):
    """Walk relative to the user's home, refusing directory symlinks and writable shared parents."""
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = os.open(home, flags)
    try:
        for directory in (".config", "neinos-kern"):
            parent = os.fstat(fd)
            if parent.st_uid != os.getuid() or parent.st_mode & 0o022:
                raise RemoteError("KERN configuration must be owned and writable only by your account.")
            if create:
                try:
                    os.mkdir(directory, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(directory, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise RemoteError("KERN configuration must be owned and writable only by your account.")
        yield fd
    finally:
        os.close(fd)


def read_file(directory, name, maximum, secret=False):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=directory)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid()
                or info.st_mode & (0o077 if secret else 0o022)):
            raise RemoteError("Unsafe KERN configuration file permissions. Restore private account ownership.")
        data = os.read(fd, maximum + 1)
        if len(data) > maximum:
            raise RemoteError("The KERN configuration file is too large.")
        return data
    finally:
        os.close(fd)


def load(home):
    try:
        with config_directory(home) as directory:
            data = read_file(directory, PRIVATE_FILE, 16384, secret=True)
        record = json.loads(data)
        return checked(record["endpoint"], record["model"], record["token"])
    except FileNotFoundError:
        return None
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        raise RemoteError("The remote provider profile is unreadable. Check its location and permissions.") from None


def write_file(directory, name, data):
    temporary = ".provider-" + secrets.token_hex(16)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, name, src_dir_fd=directory, dst_dir_fd=directory)
        os.fsync(directory)
    finally:
        try:
            os.unlink(temporary, dir_fd=directory)
        except FileNotFoundError:
            pass


def exchange(profile, body):
    """One direct POST. http.client neither reads proxy settings nor follows redirects."""
    target = urlsplit(profile["endpoint"])
    connection = http.client.HTTPSConnection(target.hostname, target.port or 443,
                                             context=ssl.create_default_context(), timeout=12)
    try:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if profile["token"]:
            headers["Authorization"] = "Bearer " + profile["token"]
        connection.connect()
        connection.sock.settimeout(MAX_SECONDS)
        connection.request("POST", target.path, body=json.dumps(body).encode(), headers=headers)
        response = connection.getresponse()
        if response.status != 200:
            if 300 <= response.status < 400:
                raise RemoteError("The configured provider redirected the request. Enter its final HTTPS endpoint.")
            if response.status in (401, 403):
                raise RemoteError("The remote provider rejected authorization. Check its token and model name.")
            raise RemoteError("The remote provider rejected the request. Check model access and llama.cpp grammar support.")
        data = response.read(MAX_RESPONSE + 1)
        if len(data) > MAX_RESPONSE:
            raise RemoteError("The remote provider exceeded the response-size limit.")
        return data
    finally:
        connection.close()


def worker():
    # Keep secrets out of argv, environment, stderr and core dumps.
    import resource
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    try:
        packet = json.loads(sys.stdin.buffer.read(65537))
        profile = checked(**packet["profile"])
        data = exchange(profile, packet["body"])
        sys.stdout.buffer.write(b"1" + data)
    except RemoteError as exc:
        sys.stdout.buffer.write(b"0" + str(exc).encode("ascii"))
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException, RecursionError):
        sys.stdout.buffer.write(b"0Could not reach the configured provider over verified HTTPS.")
    return 0


def send(profile, body, deadline, cancelled):
    def check_time():
        if cancelled():
            raise RemoteError("Remote synthesis cancelled.")
        if time.monotonic() >= deadline:
            raise RemoteError("The remote provider exceeded the request deadline.")

    check_time()
    packet = json.dumps({"profile": profile, "body": body}).encode()
    if len(packet) > 65536:
        raise RemoteError("The remote synthesis request exceeds its size limit.")
    runner = str(Path(__file__).with_name("model_runner.py"))
    child = subprocess.Popen([sys.executable, "-I", runner, str(os.getpid()), sys.executable,
                              "-I", str(Path(__file__).resolve())],
                             env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            check_time()
            try:
                output, _ = child.communicate(packet, timeout=0.15)
                break
            except subprocess.TimeoutExpired:
                packet = None
        check_time()
        if child.returncode != 0 or not output:
            raise RemoteError("The remote transport ended before it received a response.")
        if output[:1] == b"0":
            # The trusted worker emits only fixed error strings on its error channel.
            raise RemoteError(output[1:].decode("ascii"))
        if output[:1] != b"1" or len(output) > MAX_RESPONSE + 1:
            raise RemoteError("The remote transport returned an invalid response.")
        try:
            return json.loads(output[1:])
        except (ValueError, RecursionError):
            raise RemoteError("The remote provider returned malformed JSON.") from None
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate()


if __name__ == "__main__":
    sys.exit(worker())
