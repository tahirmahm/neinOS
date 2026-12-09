import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from models import CATALOG, DISABLED, HERE, MODELS, ModelError, ModelManager, lock


class ModelManagerTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        home = Path(self.home.name)
        self.manager = ModelManager(home=home, bundled=home / "image", runtime=home / "llama-server")
        self.manager.bundled.mkdir()
        self.contents = b"small transfer fixture"
        self.id = "qwen3.5-2b"
        self.model = dict(MODELS[self.id], bytes=len(self.contents), sha256=hashlib.sha256(self.contents).hexdigest())
        self.patch = patch.dict(MODELS, {self.id: self.model})
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.source = home / "input.gguf"
        self.source.write_bytes(self.contents)

    def test_exact_import_select_disable_and_reopen(self):
        self.assertEqual(self.manager.selected(), DISABLED)
        updates = []
        self.manager.install(self.id, self.source, updates.append)
        self.assertEqual(updates[-1], 100)
        self.manager.select(self.id)
        with self.manager.verified() as (model, stream):
            self.assertEqual(model["id"], self.id)
            self.assertEqual(stream.read(), self.contents)
        reopened = ModelManager(home=self.home.name, bundled=self.manager.bundled)
        self.assertEqual(reopened.selected(), self.id)
        self.manager.disable()
        self.assertEqual(reopened.selected(), DISABLED)
        with self.assertRaises(ModelError):
            with reopened.verified():
                self.fail("disabled model started")

    def test_existing_copy_preserved_after_bad_import_or_cancel(self):
        self.manager.install(self.id, self.source)
        self.manager.select(self.id)
        self.source.write_bytes(self.contents[::-1])
        with self.assertRaisesRegex(ModelError, "SHA-256"):
            self.manager.install(self.id, self.source)
        with self.assertRaisesRegex(ModelError, "cancelled"):
            self.manager.install(self.id, self.source, cancelled=lambda: True)
        with self.manager.verified() as (_, stream):
            self.assertEqual(stream.read(), self.contents)
        self.assertFalse(any(self.manager.directory.glob(".install-*")))

    def test_reading_weights_obeys_cancellation_and_deadline(self):
        self.manager.install(self.id, self.source)
        self.manager.select(self.id)
        for limits, message in (({"cancelled": lambda: True}, "cancelled"), ({"deadline": 0}, "timed out")):
            with self.subTest(message=message), self.assertRaisesRegex(ModelError, message):
                with self.manager.verified(**limits):
                    self.fail("weights opened after the operation had ended")

    def test_verified_rejects_same_size_corruption(self):
        self.manager.install(self.id, self.source)
        self.manager.select(self.id)
        self.manager.path(self.model).write_bytes(self.contents[::-1])
        with self.assertRaisesRegex(ModelError, "integrity"):
            with self.manager.verified():
                self.fail("corrupt weights accepted")

    def test_complete_autoselects_bundled_candidate_and_lite_remains_off(self):
        self.assertFalse(self.manager.status()["models"][0]["installed"])
        (self.manager.bundled / self.model["filename"]).write_bytes(self.contents)
        state = self.manager.status()
        self.assertEqual(state["selected"], self.id)
        self.assertTrue(state["models"][0]["bundled"])
        with self.assertRaisesRegex(ModelError, "system image"):
            self.manager.remove(self.id)
        self.manager.disable()
        self.assertEqual(self.manager.selected(), DISABLED)

    def test_remove_resets_preference_and_missing_model_cannot_be_selected(self):
        self.manager.install(self.id, self.source)
        self.manager.select(self.id)
        self.manager.remove(self.id)
        self.assertEqual(self.manager.selected(), DISABLED)
        with self.assertRaises(ModelError):
            self.manager.select(self.id)
        with self.assertRaises(ModelError):
            self.manager.select("https://example.test/weights")

    def test_mutations_are_serialized(self):
        with lock(self.manager.config / "management.lock", "busy"):
            with self.assertRaisesRegex(ModelError, "Another window"):
                self.manager.disable()

    def test_pinned_license_and_optional_model_are_exposed(self):
        license = CATALOG["license"]
        self.assertEqual(hashlib.sha256((HERE / "models" / license["file"]).read_bytes()).hexdigest(),
                         license["sha256"])
        self.assertFalse(MODELS["qwen3.5-4b"]["automatic"])


if __name__ == "__main__":
    unittest.main()
