"""Remote-provider contract checks. The network fixture accepts TLS on loopback and sends no application data."""

import http.client
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import remote_provider as remote
from models import DISABLED, ModelError, ModelManager, lock
from synthesis import SynthesisError, synthesize, synthesize_patch

URL = "https://provider.example/v1/chat/completions"
TOKEN = "fixture-secret"
SOURCE = {"version": 1, "title": "Count", "fields": [{"id": "in_count", "label": "Count", "kind": "number", "default": 3}],
          "outputs": [{"id": "out_count", "label": "Double", "formula": "in_count + in_count"}]}


def response(source):
    return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(source)}}]}


class RemoteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.manager = ModelManager(home=self.home, bundled=self.home / "empty")

    def configure(self):
        self.manager.configure_remote(URL, "fixture-model", TOKEN)

    def test_explicit_opt_in_and_replace_forget(self):
        self.configure()
        self.assertEqual(self.manager.selected(), DISABLED)
        profile = self.manager.config / remote.PRIVATE_FILE
        self.assertEqual(profile.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.manager.status()["remote"], {"endpoint": URL, "model": "fixture-model"})
        with patch.object(remote, "send") as network, self.assertRaisesRegex(SynthesisError, "disabled"):
            synthesize("A worksheet", manager=self.manager)
        network.assert_not_called()
        self.manager.select(remote.REMOTE)
        self.assertEqual(self.manager.selected(), remote.REMOTE)
        self.manager.configure_remote(URL, "replacement")
        self.assertEqual(self.manager.selected(), DISABLED)
        self.assertNotIn(TOKEN, profile.read_text())
        self.manager.select(remote.REMOTE)
        self.manager.forget_remote()
        self.assertFalse(profile.exists())
        self.assertEqual(self.manager.selected(), DISABLED)

    def test_unsafe_endpoints_and_headers(self):
        for endpoint in ("http://host/chat", "https://user@host/chat", "https://user:pass@host/chat",
                         "https://host/chat?key=key", "https://host/chat#x", "https://host:99999/chat",
                         "https://host/chat\r\nheader", "https://host\\bad/chat", "https://"):
            with self.subTest(endpoint=endpoint), self.assertRaises(ModelError):
                self.manager.configure_remote(endpoint, "model")
        for model, token in (("", ""), ("model\nother", ""), ("model", "key\nnew-header"),
                             ("model", "long" * 2048)):
            with self.subTest(model=model), self.assertRaises(ModelError):
                self.manager.configure_remote(URL, model, token)

    def test_symlink_directory_preferences_and_files(self):
        actual = self.home / "outside"
        actual.mkdir()
        (self.home / ".config").symlink_to(actual, target_is_directory=True)
        with self.assertRaises(ModelError):
            self.configure()
        self.assertEqual(list(actual.iterdir()), [])
        (self.home / ".config").unlink()
        self.configure()
        profile = self.manager.config / remote.PRIVATE_FILE
        external = actual / "unrelated"
        external.write_text("unchanged")
        profile.unlink()
        profile.symlink_to(external)
        with self.assertRaises(ModelError):
            self.manager.select(remote.REMOTE)
        self.configure()
        self.assertEqual(external.read_text(), "unchanged")
        self.assertFalse(profile.is_symlink())
        profile.chmod(0o644)
        with self.assertRaises(ModelError):
            self.manager.select(remote.REMOTE)
        profile.chmod(0o600)
        os.link(profile, actual / "linked")
        with self.assertRaises(ModelError):
            self.manager.remote_profile()
        self.manager.preference.symlink_to(external)
        with self.assertRaises(ModelError):
            self.manager.selected()

    def test_bundled_default_stays_offline_after_remote_configuration(self):
        with patch("models.installed", return_value=True):
            self.configure()
            self.assertEqual(self.manager.selected(), "qwen3.5-2b")
            with patch.object(remote, "send") as network, self.assertRaises(SynthesisError):
                synthesize("Create a worksheet", manager=self.manager)
            network.assert_not_called()

    def test_remote_and_local_use_same_validator_and_sis_compiler(self):
        self.configure()
        self.manager.select(remote.REMOTE)
        metrics = {}
        with patch.object(remote, "send", return_value=response(SOURCE)) as network, \
                patch("synthesis.session", side_effect=AssertionError("unexpected local fallback")):
            program = synthesize("Double my count", manager=self.manager, metrics=metrics)
        self.assertEqual(program["outputs"][0]["args"], ["in_count", "in_count"])
        profile, body, deadline, stopped = network.call_args.args
        self.assertEqual(profile["token"], TOKEN)
        self.assertEqual(body["model"], "fixture-model")
        self.assertIn("root ::= program", body["grammar"])
        self.assertNotIn(TOKEN, json.dumps([body, metrics]))
        self.assertLessEqual(deadline - time.monotonic(), remote.MAX_SECONDS)
        self.assertFalse(stopped())
        self.manager.disable()
        self.assertTrue(stopped())

    def test_patch_exposes_port_interface_and_excludes_private_field_values(self):
        self.configure()
        self.manager.select(remote.REMOTE)
        base = {"version": 1, "title": "Private notes", "fields": [
            {"id": "first", "label": "Note", "kind": "text", "default": "private saved text"}],
            "outputs": [{"id": "label", "label": "Long note", "op": "concat", "args": ["first", "first"]}]}
        change = {"fields": [], "outputs": [{"id": "out_ext1_new", "label": "Joined", "formula": "concat(first,label)"}]}
        with patch.object(remote, "send", return_value=response(change)) as network:
            result = synthesize_patch("Join note and long note", base, manager=self.manager)
        body = network.call_args.args[1]
        request_text = json.dumps(body)
        self.assertIn("root ::= patch", body["grammar"])
        self.assertIn("Long note", request_text)
        self.assertNotIn("private saved text", request_text)
        self.assertNotIn("Private notes", request_text)
        self.assertEqual(result["outputs"][0]["op"], "concat")

    def test_bounded_repairs_and_no_fallback_on_network_failure(self):
        self.configure()
        self.manager.select(remote.REMOTE)
        invalid = {**SOURCE, "outputs": [{"id": "out_count", "label": "Wrong", "formula": "unknown + in_count"}]}
        with patch.object(remote, "send", return_value=response(invalid)) as network, \
                self.assertRaisesRegex(SynthesisError, "two invalid"):
            synthesize("Make a worksheet", manager=self.manager)
        self.assertEqual(network.call_count, 2)
        with patch.object(remote, "send", side_effect=remote.RemoteError("Provider unavailable")) as network, \
                patch("synthesis.session", side_effect=AssertionError("unexpected local fallback")), \
                self.assertRaisesRegex(SynthesisError, "Provider unavailable"):
            synthesize("Make a worksheet", manager=self.manager)
        self.assertEqual(network.call_count, 1)

    def test_active_request_prevents_changing_destination(self):
        self.configure()
        self.manager.select(remote.REMOTE)
        with lock(self.manager.config / "synthesis.lock", "busy"), self.assertRaises(ModelError):
            self.manager.configure_remote("https://other.example/new", "other")
        self.assertEqual(self.manager.remote_profile()["endpoint"], URL)

    def test_direct_transport_headers_redirect_size_and_server_errors(self):
        profile = remote.checked(URL, "model", TOKEN)
        with patch.object(http.client, "HTTPSConnection") as constructor:
            client = constructor.return_value
            reply = client.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b"{}"
            self.assertEqual(remote.exchange(profile, {}), b"{}")
            self.assertEqual(constructor.call_args.args[:2], ("provider.example", 443))
            self.assertEqual(client.request.call_args.args[:2], ("POST", "/v1/chat/completions"))
            self.assertEqual(client.request.call_args.kwargs["headers"]["Authorization"], "Bearer " + TOKEN)
            self.assertEqual(reply.read.call_args.args, (remote.MAX_RESPONSE + 1,))
            remote.exchange({**profile, "token": ""}, {})
            self.assertNotIn("Authorization", client.request.call_args.kwargs["headers"])
            for status, error in ((302, "redirected"), (403, "authorization"), (503, "rejected")):
                reply.status = status
                client.reset_mock()
                with self.assertRaisesRegex(remote.RemoteError, error) as raised:
                    remote.exchange(profile, {})
                self.assertEqual(client.request.call_count, 1)
                self.assertNotIn(TOKEN, str(raised.exception))
            reply.status = 200
            reply.read.return_value = b"x" * (remote.MAX_RESPONSE + 1)
            with self.assertRaisesRegex(remote.RemoteError, "size"):
                remote.exchange(profile, {})

    def test_worker_deadline_and_cancellation_during_tls(self):
        # Only the TLS ClientHello reaches this loopback listener. It never completes TLS.
        for mode in ("cancelled", "deadline"):
            with self.subTest(mode=mode), socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                listener.listen(1)
                listener.settimeout(4)
                accepted = threading.Event()
                finish = threading.Event()

                def hold():
                    with listener.accept()[0]:
                        accepted.set()
                        finish.wait(3)

                thread = threading.Thread(target=hold)
                thread.start()
                profile = remote.checked(f"https://127.0.0.1:{listener.getsockname()[1]}/completion", "fixture", "")
                try:
                    deadline = time.monotonic() + (0.6 if mode == "deadline" else 3)
                    with self.assertRaisesRegex(remote.RemoteError, mode):
                        remote.send(profile, {}, deadline, lambda: mode == "cancelled" and accepted.is_set())
                    self.assertTrue(accepted.is_set())
                finally:
                    finish.set()
                    thread.join(5)


if __name__ == "__main__":
    unittest.main()
