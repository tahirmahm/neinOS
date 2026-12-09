"""Install and select versioned local GGUFs. No provider is contacted by status or selection."""

import argparse
import getpass
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

import remote_provider

HERE = Path(__file__).resolve().parent
CATALOG = json.loads((HERE / "models/catalog.json").read_text())
MODELS = {model["id"]: model for model in CATALOG["models"]}
RUNTIME = Path("/usr/lib/neinos/llama/llama-server")
BLOCK = 1024 * 1024
DISABLED = "disabled"


class ModelError(RuntimeError):
    """Text suitable for an offline model-management UI."""


class ModelRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        hosts = {"huggingface.co", "cdn-lfs.huggingface.co", "cdn-lfs.hf.co",
                 "cas-bridge.xethub.hf.co", "us.aws.cdn.hf.co", "cdn-lfs-us-1.hf.co"}
        if (target.scheme != "https" or target.hostname not in hosts or target.username
                or target.password or target.port not in (443, None)):
            raise ModelError("The model source redirected to an unrecognized location. Import a verified GGUF.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


@contextmanager
def lock(path, message):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ModelError(message) from exc
        yield
    finally:
        os.close(fd)


def known(model_id):
    try:
        return MODELS[model_id]
    except KeyError:
        raise ModelError("Choose a model from the KERN catalog.") from None


def source_file(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise ModelError("Choose a regular GGUF model file.")
    return os.fdopen(fd, "rb")


def installed(path, model):
    try:
        info = path.lstat()
        return stat.S_ISREG(info.st_mode) and info.st_size == model["bytes"]
    except FileNotFoundError:
        return False


class ModelManager:
    def __init__(self, *, home=None, bundled=None, runtime=RUNTIME):
        # Production paths match the image layout. Overloads are for staging and tests.
        home = Path.home() if home is None else Path(home)
        self.home = home
        self.directory = home / ".local/share/neinos-kern/models"
        self.config = home / ".config/neinos-kern"
        self.preference = self.config / "model"
        self.bundled = Path(bundled) if bundled is not None else HERE / "models"
        self.runtime = Path(runtime)

    def selected(self):
        try:
            with remote_provider.config_directory(self.home) as directory:
                model_id = remote_provider.read_file(directory, "model", 80).decode("ascii").strip()
        except FileNotFoundError:
            # Packaging stages exactly one qualified model in Complete. Lite never guesses
            # that an additional download, including the optional 4B, should be activated.
            for model in MODELS.values():
                if model["automatic"] and installed(self.bundled / model["filename"], model):
                    return model["id"]
            return DISABLED
        except (OSError, UnicodeError, remote_provider.RemoteError):
            raise ModelError("The provider selection is unreadable. Check its location and permissions.") from None
        if model_id not in (DISABLED, remote_provider.REMOTE):
            known(model_id)
        return model_id

    def path(self, model):
        name = model["filename"]
        bundled = self.bundled / name
        if installed(bundled, model):
            return bundled
        user_file = self.directory / name
        if installed(user_file, model):
            return user_file
        raise ModelError(f"Open KERN Models to download or import {model['name']}.")

    def status(self):
        selected = self.selected()
        rows = []
        for model in MODELS.values():
            name = model["filename"]
            bundled = installed(self.bundled / name, model)
            rows.append({**model, "installed": bundled or installed(self.directory / name, model),
                         "bundled": bundled, "selected": model["id"] == selected})
        try:
            profile = self.remote_profile()
            public = {key: profile[key] for key in ("endpoint", "model")} if profile else {}
        except ModelError as exc:
            public = {"error": str(exc)}
        return {"selected": selected, "remote": public, "runtime": self.runtime.is_file() and os.access(self.runtime, os.X_OK),
                "models": rows}

    def _set_preference(self, model_id):
        with remote_provider.config_directory(self.home, create=True) as directory:
            remote_provider.write_file(directory, "model", (model_id + "\n").encode("ascii"))

    def remote_profile(self):
        try:
            return remote_provider.load(self.home)
        except remote_provider.RemoteError as exc:
            raise ModelError(str(exc)) from None

    def configure_remote(self, endpoint, model, token=""):
        try:
            profile = remote_provider.checked(endpoint, model, token)
            with remote_provider.config_directory(self.home, create=True) as directory:
                with lock(self.config / "management.lock", "Another window is changing KERN Models."), \
                        lock(self.config / "synthesis.lock", "Finish or cancel synthesis before changing the endpoint."):
                    if self.selected() == remote_provider.REMOTE:
                        self._set_preference(DISABLED)
                    remote_provider.write_file(directory, remote_provider.PRIVATE_FILE, json.dumps(profile).encode())
        except remote_provider.RemoteError as exc:
            raise ModelError(str(exc)) from None
        except OSError:
            raise ModelError("Unable to save private provider settings. Check ownership and directory permissions.") from None

    def forget_remote(self):
        try:
            with remote_provider.config_directory(self.home, create=True) as directory:
                with lock(self.config / "management.lock", "Another window is changing KERN Models."), \
                        lock(self.config / "synthesis.lock", "Finish or cancel synthesis before removing the endpoint."):
                    if self.selected() == remote_provider.REMOTE:
                        self._set_preference(DISABLED)
                    try:
                        os.unlink(remote_provider.PRIVATE_FILE, dir_fd=directory)
                    except FileNotFoundError:
                        pass
        except (remote_provider.RemoteError, OSError):
            raise ModelError("Unable to remove the private provider settings. Check directory permissions.") from None

    def select(self, model_id):
        with lock(self.config / "management.lock", "Another window is changing KERN Models."):
            if model_id == remote_provider.REMOTE:
                if self.remote_profile() is None:
                    raise ModelError("Configure and save an HTTPS provider before selecting it.")
            else:
                self.path(known(model_id))
            self._set_preference(model_id)

    def disable(self):
        with lock(self.config / "management.lock", "Another window is changing KERN Models."):
            self._set_preference(DISABLED)

    def remove(self, model_id):
        model = known(model_id)
        with lock(self.config / "management.lock", "Another window is changing KERN Models."):
            if installed(self.bundled / model["filename"], model):
                raise ModelError("This model is part of the system image. Disable synthesis to stop using it.")
            if self.selected() == model_id:
                self._set_preference(DISABLED)
            (self.directory / model["filename"]).unlink(missing_ok=True)

    def install(self, model_id, source_path=None, progress=lambda percent: None, cancelled=None):
        model = known(model_id)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with lock(self.config / "management.lock", "Another window is changing KERN Models."):
            if installed(self.bundled / model["filename"], model):
                raise ModelError("This model is already part of the system image.")
            if shutil.disk_usage(self.directory).free < model["bytes"] + 32 * BLOCK:
                raise ModelError(f"Free at least {(model['bytes'] + 32 * BLOCK) // BLOCK + 1} MiB to install this model.")
            url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{model['filename']}"
            try:
                if source_path is None:
                    source = build_opener(ModelRedirect()).open(Request(url), timeout=30)
                else:
                    source = source_file(source_path)
                with source:
                    self._copy(source, model, progress, cancelled)
            except OSError as exc:
                raise ModelError("Could not read the pinned model. Check storage and connectivity or import a GGUF.") from exc

    def _copy(self, source, model, progress, cancelled):
        deadline = time.monotonic() + 3600
        fd, name = tempfile.mkstemp(prefix=".install-", dir=self.directory)
        digest = hashlib.sha256()
        total, previous = 0, -1
        try:
            with os.fdopen(fd, "wb") as stream:
                while True:
                    if cancelled and cancelled():
                        raise ModelError("Model installation cancelled.")
                    if time.monotonic() >= deadline:
                        raise ModelError("Model installation timed out. Retry or import a local GGUF.")
                    chunk = source.read(BLOCK)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > model["bytes"]:
                        raise ModelError("The model exceeds its catalog size.")
                    digest.update(chunk)
                    stream.write(chunk)
                    percent = min(99, total * 100 // model["bytes"])
                    if percent != previous:
                        progress(percent)
                        previous = percent
                if total != model["bytes"] or digest.hexdigest() != model["sha256"]:
                    raise ModelError("Model size or SHA-256 verification failed. Obtain the catalog GGUF and retry.")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.directory / model["filename"])
            progress(100)
        finally:
            Path(name).unlink(missing_ok=True)

    @contextmanager
    def verified(self, *, deadline=None, cancelled=None):
        model_id = self.selected()
        if model_id == DISABLED:
            raise ModelError("Synthesis is disabled. Choose an installed model in KERN Models.")
        model = known(model_id)
        path = self.path(model)
        with source_file(path) as stream:
            digest = hashlib.sha256()
            while True:
                if cancelled and cancelled():
                    raise ModelError("Model synthesis cancelled.")
                if deadline is not None and time.monotonic() >= deadline:
                    raise ModelError("Reading the local model timed out. Check disk health or choose a smaller model.")
                chunk = stream.read(BLOCK)
                if not chunk:
                    break
                digest.update(chunk)
            if (os.fstat(stream.fileno()).st_size != model["bytes"]
                    or digest.hexdigest() != model["sha256"]):
                raise ModelError("Model integrity verification failed. Reinstall the selected model.")
            stream.seek(0)
            yield model, stream


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status")
    commands.add_parser("disable")
    remote = commands.add_parser("configure-remote", help="Save a provider without activating it")
    remote.add_argument("endpoint")
    remote.add_argument("model")
    remote.add_argument("--with-token", action="store_true", help="Prompt privately for a bearer token")
    commands.add_parser("forget-remote")
    for action in ("install", "select", "remove"):
        command = commands.add_parser(action)
        command.add_argument("id", choices=[*MODELS, remote_provider.REMOTE] if action == "select" else MODELS)
        if action == "install":
            command.add_argument("--file", type=Path, help="Import an exact copy of the catalog GGUF")
    args = parser.parse_args()
    manager = ModelManager()
    try:
        if args.command == "status":
            print(json.dumps(manager.status(), indent=2))
        elif args.command == "configure-remote":
            if args.with_token and not os.isatty(0):
                raise ModelError("Enter the bearer token in a private terminal or KERN Models.")
            manager.configure_remote(args.endpoint, args.model, getpass.getpass("Bearer token: ") if args.with_token else "")
        elif args.command == "forget-remote":
            manager.forget_remote()
        elif args.command == "install":
            manager.install(args.id, args.file)
        elif args.command == "disable":
            manager.disable()
        elif args.command == "select":
            manager.select(args.id)
        else:
            manager.remove(args.id)
    except (OSError, ModelError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
