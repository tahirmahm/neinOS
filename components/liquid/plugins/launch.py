#!/usr/bin/env python3
"""Native desktop manager for the local data-only Fabric catalog."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys

from PySide6.QtCore import QFileSystemWatcher, QObject, Property, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine

from manifest import EXAMPLE_ID, MAX_TEXT, OPERATIONS, display_label, load_manifest
from neinos_ipc import RequestError, call


HERE = Path(__file__).resolve().parent
STATES = {"active": "Active", "inactive": "Inactive", "revoked": "Revoked"}
RPC_ERRORS = {
    "method_unavailable": "Update neinOS to a version with the Fabric catalog.",
    "invalid_params": "The catalog rejected this request. Check the declaration and try again.",
    "invalid_manifest": "The catalog rejected this manifest.",
    "incompatible_plugin": "Choose a Fabric v1 manifest.",
    "invalid_plugin_id": "The plugin identifier is invalid.",
    "unsupported_plugin_scope": "Plugins can request access only to text entered in this window.",
    "plugin_already_installed": "This plugin is already installed. Refresh to see its current state.",
    "plugin_catalog_full": "The catalog is full. Remove a plugin before installing another.",
    "plugin_not_installed": "This plugin was removed. Refresh the catalog.",
    "plugin_inactive": "This plugin is inactive. Review its access and activate it to continue.",
    "plugin_revoked": "Permission for this plugin was revoked. Refresh the catalog.",
    "plugin_input_too_large": "This plugin accepts less text. Shorten it and try again.",
    "plugin_output_too_large": "The result exceeded the plugin’s output limit. Try a shorter input.",
    "plugin_storage_unavailable": "The plugin catalog is unavailable. Try signing out and in again.",
    "denied": "The system denied this plugin action.",
}
STALE_CATALOG_ERRORS = {
    "method_unavailable", "plugin_already_installed", "plugin_not_installed", "plugin_inactive",
    "plugin_revoked", "plugin_storage_unavailable", "plugin_unavailable",
}
ACTION_NOTICES = {
    "install": "Plugin installed. Review its access to activate it.",
    "activate": "Plugin activated.",
    "suspend": "Plugin suspended.",
    "revoke": "Plugin permission revoked.",
    "remove": "Plugin removed.",
    "invoke": "Run complete.",
}


def example_manifest():
    installed = HERE / "normalize-whitespace.json"
    return installed if installed.is_file() else HERE.parents[1] / "fabric/examples/normalize-whitespace.json"


def catalog_row(row):
    title, purpose = OPERATIONS[row["operation"]]
    return {
        "id": row["id"], "title": title, "purpose": purpose, "version": row["version"],
        "publisher": display_label(row["publisher"]), "state": row["state"], "stateLabel": STATES[row["state"]],
    }


class PluginManager(QObject):
    changed = Signal()
    itemsChanged = Signal()
    appearanceChanged = Signal()
    finished = Signal(str, object, str, bool)

    def __init__(self):
        super().__init__()
        self._catalog = {}
        self._selected = ""
        self._preview = {}
        self._notice = ""
        self._kind = "info"
        self._output = {}
        self._busy = False
        self._online = False
        self._closing = False
        self._appearance = {}
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="fabric-ui")
        self.finished.connect(self._receive, Qt.ConnectionType.QueuedConnection)
        self._settings = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "neinos-shell/settings.json"
        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(self._load_appearance)
        self._watcher.fileChanged.connect(self._load_appearance)
        self._load_appearance()
        QTimer.singleShot(0, self.refresh)

    @Slot()
    def _load_appearance(self):
        for path in (self._settings.parent.parent, self._settings.parent, self._settings):
            known = self._watcher.files() + self._watcher.directories()
            if path.exists() and str(path) not in known:
                self._watcher.addPath(str(path))
        try:
            preferences = json.loads(self._settings.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            preferences = {}
        if not isinstance(preferences, dict):
            preferences = {}
        scheme = preferences.get("scheme")
        appearance = {
            "scheme": scheme if scheme in ("system", "light", "dark") else "system",
            "reducedMotion": preferences.get("reducedMotion") is True,
        }
        if appearance != self._appearance:
            self._appearance = appearance
            self.appearanceChanged.emit()

    @Property("QVariantMap", notify=appearanceChanged)
    def appearance(self):
        return self._appearance

    @Property("QVariantList", notify=itemsChanged)
    def items(self):
        return list(self._catalog.values())

    @Property("QVariantMap", notify=changed)
    def view(self):
        plugin = self._catalog.get(self._selected, {})
        if self._preview:
            title, purpose = OPERATIONS[self._preview["operation"]]
            plugin = {
                "id": self._preview["id"], "title": title, "purpose": purpose, "state": "preview",
                "stateLabel": "Ready to install", "version": self._preview["version"],
                "publisher": self._preview["publisher"], "source": self._preview["provenance"],
                "inputLimit": self._preview["budgets"]["input_bytes"],
                "outputLimit": self._preview["budgets"]["output_bytes"],
            }
        return {
            "plugin": plugin, "busy": self._busy, "online": self._online,
            "exampleAvailable": EXAMPLE_ID not in self._catalog,
            "duplicate": bool(self._preview) and self._preview["id"] in self._catalog,
            "notice": self._notice, "kind": self._kind, "output": self._output,
        }

    def _announce(self, message="", kind="info"):
        self._notice, self._kind = message, kind
        self.changed.emit()

    def _submit(self, action, method, params):
        if self._busy or self._closing:
            return
        self._busy = True
        if action == "invoke":
            self._output = {}
        self._announce("Working…", "busy")
        future = self._pool.submit(call, method, params, timeout=5)

        def completed(job):
            needs_refresh = False
            try:
                result = job.result()
                if not isinstance(result, dict):
                    raise ValueError("Expected object response")
                error = ""
            except RequestError as failure:
                result = None
                needs_refresh = failure.code in STALE_CATALOG_ERRORS
                error = RPC_ERRORS.get(failure.code, "The local service rejected this action. Refresh and try again.")
            except (OSError, ValueError, KeyError, RecursionError):
                result = None
                needs_refresh = True
                error = "The plugin service did not respond. Refresh to check the current status."
            if not self._closing:
                self.finished.emit(action, result, error, needs_refresh)

        future.add_done_callback(completed)

    @Slot(str, object, str, bool)
    def _receive(self, action, response, error, needs_refresh):
        self._busy = False
        if error:
            if action == "list" or needs_refresh:
                self._online = False
            self._announce(error, "error")
            return
        before = self._catalog.copy()
        try:
            if action == "list":
                rows = (catalog_row(row) for row in response["plugins"])
                self._catalog = {row["id"]: row for row in rows}
                self._online = True
            elif action == "invoke":
                output = response["output"]
                if output["kind"] == "text":
                    text = output["text"]
                elif output["kind"] == "statistics":
                    text = "{words:,} words · {lines:,} lines · {bytes:,} bytes".format(**output)
                else:
                    raise ValueError("Unknown result kind")
                self._output = {"ready": True, "text": text}
            elif action == "remove":
                self._catalog.pop(response["id"], None)
            else:
                plugin = catalog_row(response)
                self._catalog[plugin["id"]] = plugin
                if action == "install":
                    self._selected = plugin["id"]
                    self._preview = {}
            if self._selected and self._selected not in self._catalog:
                self._selected = next(iter(self._catalog), "")
            elif action == "list" and not self._selected and not self._preview:
                self._selected = next(iter(self._catalog), "")
            if before != self._catalog:
                self._catalog = dict(sorted(self._catalog.items()))
                self.itemsChanged.emit()
        except (KeyError, TypeError, ValueError):
            self._online = False
            self._announce("The service returned an unexpected result. Refresh to check the current status.", "error")
            return
        notice = ACTION_NOTICES.get(action, "")
        self._announce(notice, "success" if notice else "info")

    @Slot()
    def refresh(self):
        self._submit("list", "plugins.list", {})

    @Slot(str)
    def select(self, plugin_id):
        if not self._busy and plugin_id in self._catalog:
            self._selected = plugin_id
            self._preview, self._output = {}, {}
            self._announce()

    def _review(self, path):
        if self._busy:
            return
        try:
            preview = load_manifest(path)
        except ValueError as error:
            self._announce(str(error), "error")
            return
        except OSError:
            self._announce("The manifest could not be opened. Choose an accessible JSON file.", "error")
            return
        self._selected = ""
        self._preview, self._output = preview, {}
        self._announce()

    @Slot()
    def reviewExample(self):
        self._review(example_manifest())

    @Slot(QUrl)
    def reviewFile(self, url):
        if url.isLocalFile():
            self._review(Path(url.toLocalFile()))

    @Slot()
    def install(self):
        if self._online and self._preview and self._preview["id"] not in self._catalog:
            self._submit("install", "plugins.install", {"manifest": self._preview})

    @Slot(str)
    def lifecycle(self, action):
        allowed = {"activate": {"inactive"}, "suspend": {"active"},
                   "revoke": {"active", "inactive"}, "remove": set(STATES)}
        plugin = self._catalog.get(self._selected)
        if (self._online and not self._busy and not self._preview and plugin
                and plugin["state"] in allowed.get(action, ())):
            self._output = {}
            self._submit(action, f"plugins.{action}", {"id": self._selected})

    @Slot(str)
    def invoke(self, value):
        plugin = self._catalog.get(self._selected, {})
        if not self._online or self._busy or plugin.get("state") != "active":
            return
        if len(value.encode("utf-8")) > MAX_TEXT:
            self._announce("The text is over 8 KiB. Shorten it and try again.", "error")
            return
        self._submit("invoke", "plugins.invoke", {"id": self._selected, "text": value})

    @Slot()
    def copyOutput(self):
        if text := self._output.get("text"):
            QGuiApplication.clipboard().setText(text)
            self._announce("Result copied.", "success")

    @Slot()
    def close(self):
        self._closing = True
        self._pool.shutdown(wait=False, cancel_futures=True)


def main():
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Plugins")
    app.setOrganizationName("neinOS")
    app.setDesktopFileName("org.neinos.Plugins")
    app.setWindowIcon(QIcon(str(HERE.parent / "design/icons/mark-dark.svg")))
    manager = PluginManager()
    app.aboutToQuit.connect(manager.close)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("plugins", manager)
    engine.load(QUrl.fromLocalFile(str(HERE / "Plugins.qml")))
    return app.exec() if engine.rootObjects() else 1


if __name__ == "__main__":
    sys.exit(main())
