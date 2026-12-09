"""Manage the packaged local inference service and the user's opted-in scope."""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MODEL_ALIAS = "qwen2.5"
MODEL = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
MODEL_SHA = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
MODEL_SIZE = 491400032
MODEL_URL = (
    "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/"
    "9217f5db79a29953eb74d5343926648285ec7e67/" + MODEL
)
MODEL_SERVICE = "neinos-model.service"
CORE_SERVICE = "neinosd.service"
RUNTIME = Path("/usr/lib/neinos/llama/llama-server")
LOOPBACK = "http://127.0.0.1:11434"
ALIAS_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}")
MANAGED = frozenset({
    "NEINOS_INFERENCE_MODE", "NEINOS_MODEL", "NEINOS_MODEL_REVISION",
    "NEINOS_PROJECT_ROOT", "NEINOS_INDEX_ROOTS",
})


class SetupError(Exception):
    """An actionable operation failure without provider or credential contents."""


class ModelRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        target = urlsplit(new_url)
        allowed = {"huggingface.co", "cdn-lfs.huggingface.co", "cdn-lfs.hf.co", "cas-bridge.xethub.hf.co"}
        if (target.scheme != "https" or target.hostname not in allowed
                or target.username is not None or target.password is not None
                or target.port not in (443, None)):
            raise SetupError("The model download redirected to an unrecognized location.")
        return super().redirect_request(request, fp, code, message, headers, new_url)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


LOOPBACK_CLIENT = build_opener(ProxyHandler({}), NoRedirect())


def private_directory(path, forbidden=0o077):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & forbidden:
        raise SetupError("The neinOS settings or model folder must be private to your account.")


def secure_fd(path, flags, mode=0o600):
    return os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, mode)


def check_private(fd):
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise SetupError("The neinOS settings file must be private to your account.")


@contextmanager
def exclusive(path):
    fd = secure_fd(path, os.O_CREAT | os.O_RDWR)
    try:
        check_private(fd)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise SetupError("Another neinOS window is updating this setting.") from error
        yield
    finally:
        os.close(fd)


class ModelSetup:
    def __init__(self, home=None):
        home = Path(home) if home is not None else Path.home()
        self.config = home / ".config" / "neinos"
        self.models = home / ".local" / "share" / "neinos-models"
        self.project = home / "Documents" / "neinOS Project"
        self.environment = self.config / "intelligence.env"
        self.weights = self.models / MODEL

    def read(self):
        try:
            fd = secure_fd(self.environment, os.O_RDONLY)
        except FileNotFoundError:
            return {}
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            check_private(source.fileno())
            lines = source.read(16385)
        if len(lines) > 16384:
            raise SetupError("The managed Intelligence settings file is too large.")
        values = {}
        for line in lines.splitlines():
            name, sep, raw = line.partition("=")
            if not sep or name not in MANAGED:
                raise SetupError("The managed Intelligence settings file contains an unknown entry.")
            try:
                value = json.loads(raw)
            except (ValueError, RecursionError) as error:
                raise SetupError("The managed Intelligence settings file is unreadable.") from error
            if not isinstance(value, str):
                raise SetupError("The managed Intelligence settings file is unreadable.")
            values[name] = value
        return values

    def update(self, updates):
        private_directory(self.config, forbidden=0o022)
        with exclusive(self.config / ".intelligence.lock"):
            previous = self.read()
            if all(previous.get(name) == value for name, value in updates.items()):
                return False
            values = previous | updates
            if not values.keys() <= MANAGED or any(
                any(ord(character) < 32 or ord(character) == 127 for character in value)
                for value in values.values()
            ):
                raise SetupError("This value cannot be saved as an Intelligence setting.")
            fd, name = tempfile.mkstemp(prefix=".intelligence-", dir=self.config)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as output:
                    for key, value in sorted(values.items()):
                        output.write(f"{key}={json.dumps(value, ensure_ascii=False)}\n")
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(name, self.environment)
            finally:
                Path(name).unlink(missing_ok=True)
            return True

    def current(self):
        values = self.read()
        try:
            info = self.weights.lstat()
            installed = (stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                         and not info.st_mode & 0o077 and info.st_size == MODEL_SIZE)
        except FileNotFoundError:
            installed = False
        return {
            "installed": installed,
            "runtime": RUNTIME.is_file(),
            "provider": values.get("NEINOS_MODEL", ""),
            "mode": values.get("NEINOS_INFERENCE_MODE", ""),
            "project": values.get("NEINOS_PROJECT_ROOT", ""),
            "managed": values.get("NEINOS_MODEL_REVISION") == MODEL_SHA,
        }

    def configure_project(self, selected):
        try:
            root = Path(selected).resolve(strict=True)
            info = root.stat()
        except OSError as error:
            raise SetupError("Choose an existing project folder.") from error
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise SetupError("Choose a folder private to your account, or create one here.")
        if ":" in str(root):
            raise SetupError("Choose a project folder whose path does not contain a colon.")
        updates = {"NEINOS_PROJECT_ROOT": str(root), "NEINOS_INDEX_ROOTS": str(root)}
        self.update(updates)
        self.control("restart", CORE_SERVICE)
        return root

    def new_project(self):
        private_directory(self.project)
        return self.configure_project(self.project)

    def revoke_project(self):
        self.update({"NEINOS_PROJECT_ROOT": "", "NEINOS_INDEX_ROOTS": ""})
        self.control("restart", CORE_SERVICE)

    def install(self, source_path, progress, cancelled):
        private_directory(self.models)
        if shutil.disk_usage(self.models).free < MODEL_SIZE + 32 * 1024 * 1024:
            raise SetupError("At least 501 MiB of free space is needed to install this model.")
        with exclusive(self.models / ".install.lock"):
            try:
                if source_path:
                    fd = secure_fd(source_path, os.O_RDONLY)
                    source = os.fdopen(fd, "rb")
                    with source:
                        info = os.fstat(source.fileno())
                        if not stat.S_ISREG(info.st_mode) or info.st_size != MODEL_SIZE:
                            raise SetupError("Select the supported Qwen 2.5 0.5B Q4_K_M model file.")
                        self.copy_model(source, progress, cancelled)
                else:
                    client = build_opener(ModelRedirect())
                    request = Request(MODEL_URL, headers={"User-Agent": "neinOS model setup"})
                    with client.open(request, timeout=20) as source:
                        length = source.headers.get("Content-Length")
                        if length and length != str(MODEL_SIZE):
                            raise SetupError("The model download reported an unexpected file size.")
                        self.copy_model(source, progress, cancelled)
            except (OSError, URLError) as error:
                raise SetupError("Could not read the model. Check the connection or import a local copy.") from error

    def copy_model(self, source, progress, cancelled):
        fd, path = tempfile.mkstemp(prefix=".qwen-download-", dir=self.models)
        digest = hashlib.sha256()
        count = 0
        last_percent = -1
        try:
            with os.fdopen(fd, "wb") as destination:
                while True:
                    if cancelled.is_set():
                        raise SetupError("Model installation cancelled.")
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    count += len(chunk)
                    if count > MODEL_SIZE:
                        raise SetupError("The model exceeded its published file size.")
                    digest.update(chunk)
                    destination.write(chunk)
                    percent = count * 100 // MODEL_SIZE
                    if percent > last_percent:
                        progress(percent)
                        last_percent = percent
                if count != MODEL_SIZE or digest.hexdigest() != MODEL_SHA:
                    raise SetupError("Model verification failed. Choose an original copy of the supported model.")
                if cancelled.is_set():
                    raise SetupError("Model installation cancelled.")
                destination.flush()
                os.fsync(destination.fileno())
            os.replace(path, self.weights)
        finally:
            Path(path).unlink(missing_ok=True)

    @staticmethod
    def control(action, unit, required=True):
        if action not in ("start", "stop", "restart", "is-active") or unit not in (MODEL_SERVICE, CORE_SERVICE):
            raise ValueError("unsupported user service operation")
        try:
            result = subprocess.run(
                ["/usr/bin/systemctl", "--user", action, unit], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=60 if action == "start" and unit == MODEL_SERVICE else 15, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            if not required:
                return False
            raise SetupError("The system could not complete the service change. Try again from Settings.") from error
        if result.returncode and required:
            raise SetupError("The system could not complete the service change. Try again from Settings.")
        return result.returncode == 0

    @staticmethod
    def test_provider(alias):
        if not ALIAS_PATTERN.fullmatch(alias):
            raise SetupError("Enter the model name reported by the local server.")
        try:
            with LOOPBACK_CLIENT.open(LOOPBACK + "/v1/models", timeout=2) as response:
                payload = response.read(65537)
            result = json.loads(payload) if len(payload) <= 65536 else None
        except (OSError, ValueError, RecursionError) as error:
            raise SetupError("The local model server did not respond on port 11434.") from error
        models = result.get("data", []) if isinstance(result, dict) else []
        if not isinstance(models, list) or not any(isinstance(item, dict) and item.get("id") == alias for item in models):
            raise SetupError("The local server did not list this model. Check its configured name.")

    def start_managed(self):
        state = self.current()
        if not state["runtime"]:
            raise SetupError("This installation does not include the local inference runtime.")
        if not state["installed"]:
            raise SetupError("Install the Qwen model before starting it.")
        self.control("start", MODEL_SERVICE)
        deadline = time.monotonic() + 55
        while time.monotonic() < deadline:
            try:
                self.test_provider(MODEL_ALIAS)
                if self.control("is-active", MODEL_SERVICE, required=False):
                    return
            except SetupError:
                pass
            time.sleep(0.7)
        raise SetupError("The model did not start. Check available memory, model integrity and port 11434.")

    def activate(self):
        self.start_managed()
        self.update({"NEINOS_INFERENCE_MODE": "local", "NEINOS_MODEL": MODEL_ALIAS, "NEINOS_MODEL_REVISION": MODEL_SHA})
        self.control("restart", CORE_SERVICE)

    def connect(self, alias):
        self.test_provider(alias)
        self.update({"NEINOS_INFERENCE_MODE": "local", "NEINOS_MODEL": alias, "NEINOS_MODEL_REVISION": ""})
        self.control("restart", CORE_SERVICE)

    def ensure_ready(self):
        state = self.current()
        if state["mode"] == "local" and state["managed"]:
            self.start_managed()

    def stop(self):
        self.update({"NEINOS_INFERENCE_MODE": "disabled"})
        self.control("restart", CORE_SERVICE)
        if RUNTIME.is_file():
            self.control("stop", MODEL_SERVICE)

    def remove(self):
        private_directory(self.models)
        with exclusive(self.models / ".install.lock"):
            state = self.current()
            if state["managed"] and state["mode"] == "local":
                self.stop()
            elif RUNTIME.is_file():
                self.control("stop", MODEL_SERVICE)
            try:
                fd = secure_fd(self.weights, os.O_RDONLY)
            except FileNotFoundError:
                return
            with os.fdopen(fd, "rb") as source:
                check_private(source.fileno())
            self.weights.unlink()
