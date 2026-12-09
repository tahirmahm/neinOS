"""Exercise the actual Models form using synthetic credentials. No provider requests are made."""

import os
from pathlib import Path
import tempfile

from PySide6.QtCore import QMetaObject
from native_workspace import find, load, QGuiApplication, wait


def main():
    with tempfile.TemporaryDirectory() as home:
        os.environ["HOME"] = home
        app = QGuiApplication([])
        engine, bridge = load(app, "models")
        window = engine.rootObjects()[0]
        root = window.contentItem()
        wait(app, lambda: bridge.page == "models" and not bridge.working and find(root, "configureRemoteButton"), "models")
        configure = find(root, "configureRemoteButton")
        assert QMetaObject.invokeMethod(configure, "clicked")
        fields = {"remoteEndpoint": "https://provider.example/v1/chat/completions",
                  "remoteModelName": "ui-fixture", "remoteToken": "synthetic-ui-token"}
        for name, value in fields.items():
            editor = find(root, name)
            assert editor.property("visible")
            editor.setProperty("text", value)
        assert QMetaObject.invokeMethod(find(root, "saveRemoteButton"), "clicked")
        wait(app, lambda: bridge.models.get("remote", {}).get("model") == "ui-fixture", "saved remote provider")
        assert "synthetic-ui-token" not in repr(bridge.models)
        assert not find(root, "remoteToken").property("text")
        assert bridge.models["selected"] != "remote"
        assert QMetaObject.invokeMethod(find(root, "selectRemoteButton"), "clicked")
        wait(app, lambda: bridge.models["selected"] == "remote", "explicit opt-in")
        assert (Path(home) / ".config/neinos-kern/remote-provider.json").stat().st_mode & 0o777 == 0o600
        bridge.modelAction("disable", "", "")
        wait(app, lambda: bridge.models["selected"] == "disabled", "provider disabled")
        print("Native remote provider save, explicit selection and disable passed with the token cleared.")


if __name__ == "__main__":
    main()
