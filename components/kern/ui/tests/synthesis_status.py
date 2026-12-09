"""Drive the native status and cancel controls through the real compact SSE parser.

The local HTTP transport and model startup are fixtures. The model weights and
generation accuracy are independently exercised on packaged images.
"""
from contextlib import contextmanager, ExitStack, redirect_stderr
import io
import json
import os
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch

from native_workspace import click, find, load, QGuiApplication, store, wait
from models import ModelManager
import synthesis
import tcg_profile


def main():
    with tempfile.TemporaryDirectory() as state, ExitStack() as stack:
        os.environ["XDG_DATA_HOME"] = state
        manager = ModelManager(home=state, bundled=state)
        app = QGuiApplication([])
        engine, bridge = load(app)
        window = engine.rootObjects()[0]
        root = window.contentItem()
        wait(app, window.isExposed, "native surface")
        stage = find(root, "operationStage")
        details = find(root, "synthesisDetails")
        cancel = find(root, "cancelOperation")
        started, loaded, prefilled, emitted = [threading.Event() for _ in range(4)]
        retry = False

        def gate(event):
            assert event.wait(8), "Timed out waiting for the UI"

        @contextmanager
        def verified(**limits):
            gate(started)
            with tempfile.TemporaryFile() as weights:
                yield {"id": "fixture", "sha256": "fixture"}, weights

        @contextmanager
        def session(*args):
            gate(loaded)
            yield "fixture"

        def request(path, route, timeout, body, progress):
            nonlocal retry
            assert body["stream"] is True
            is_patch = "root ::= patch" in body["grammar"]
            data = ({"fields": [], "outputs": [{"id": "out_ext1_third", "label": "Third", "formula": "r1 / 3"}]}
                    if is_patch else ["Visiting birds", [["Birds", 12]], [["Twice", "a+a"]]])
            if is_patch and not retry:
                retry = True
                data = {"outputs": []}  # Real validation failure triggers attempt two.

            class Stream:
                def __init__(self):
                    self.rows = iter(self.packets())

                def packets(self):
                    yield {"prompt_progress": {"processed": 91}, "choices": []}
                    gate(prefilled)
                    yield {"timings": {"predicted_n": 7}, "choices": [
                        {"delta": {"content": json.dumps(data)}, "finish_reason": "stop"}]}
                    gate(emitted)

                def readline(self, maximum):
                    item = next(self.rows, None)
                    return b"data: [DONE]\n" if item is None else b"data: " + json.dumps(item).encode() + b"\n"

            return tcg_profile.read_stream(Stream(), progress)

        stack.enter_context(patch.object(synthesis, "ModelManager", return_value=manager))
        stack.enter_context(patch.object(manager, "verified", verified))
        stack.enter_context(patch.object(synthesis, "session", session))
        stack.enter_context(patch.object(synthesis, "admission"))
        stack.enter_context(patch.object(tcg_profile, "packaged", return_value="compact"))
        stack.enter_context(patch.object(synthesis, "request", request))
        logs = stack.enter_context(redirect_stderr(io.StringIO()))
        bridge.prepare("Private text for a counter test")
        click(window, find(root, "generateButton"))

        def check(label, observed):
            wait(app, lambda: observed in label.property("text"), observed)
            assert label.isVisible()

        check(stage, "Verifying model integrity")
        assert "tokens" not in details.property("text")
        started.set()
        check(stage, "Loading the local model")
        loaded.set()
        check(stage, "Processing the prompt")
        check(details, "91 prefill tokens")
        check(details, "Attempt 1 of 2")
        prefilled.set()
        check(stage, "Generating the response")
        check(details, "7 tokens emitted")
        if output := os.environ.get("KERN_STATUS_CAPTURE"):
            window.grabWindow().save(str(Path(output)))
        emitted.set()
        wait(app, lambda: bridge.page == "workspace" and not bridge.working, "compiled draft")
        assert bridge.record["results"] == {"r1": 24}
        bridge.save()
        wait(app, lambda: bool(bridge.record.get("id")) and not bridge.working, "saved Objective")
        record = bridge.record
        observed = []
        bridge.synthesisChanged.connect(lambda: observed.append(bridge.synthesisDetails))
        bridge.extend("Private extension text")
        wait(app, lambda: bridge.record.get("preview") == "extension" and not bridge.working, "retried patch")
        assert bridge.record["results"]["out_ext1_third"] == 8
        assert any("Attempt 2 of 2" in line and "7 tokens emitted" in line for line in observed)
        bridge.discard()

        prefilled.clear()
        bridge.extend("Cancelled private extension")
        check(details, "91 prefill tokens")
        click(window, cancel)
        check(stage, "Cancelling synthesis")
        assert not cancel.isEnabled()
        prefilled.set()
        wait(app, lambda: not bridge.working, "request drained")
        assert bridge.error == "Model synthesis cancelled."
        assert bridge.record == record and store().get(record["id"])["revision"] == 1
        assert not details.isVisible()
        assert "Private" not in logs.getvalue() and "Cancelled private" not in logs.getvalue()
        window.close()
        print("PASS native verification, loading, elapsed time, SSE prefill/emission, extension retry and cancellation")


if __name__ == "__main__":
    main()
