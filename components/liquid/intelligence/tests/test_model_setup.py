"""Exercise the local setup integrity and scope boundaries without services."""

import hashlib
import io
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import model_setup


class ModelSetupTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.home = Path(self.scratch.name)
        self.setup = model_setup.ModelSetup(self.home)

    def test_project_scope_preserves_operator_env(self):
        self.setup.config.mkdir(parents=True, mode=0o755)
        self.setup.config.chmod(0o755)
        operator = self.setup.config / "service.env"
        operator.write_text("NEINOS_EMBED_MODEL=operator-choice\n")
        project = self.home / "Committed documents"
        project.mkdir(mode=0o700)
        with patch.object(self.setup, "control") as control:
            self.setup.configure_project(project)
            self.assertEqual(self.setup.read()["NEINOS_PROJECT_ROOT"], str(project))
            self.assertEqual(self.setup.environment.stat().st_mode & 0o777, 0o600)
            control.assert_called_once_with("restart", model_setup.CORE_SERVICE)
        self.assertEqual(operator.read_text(), "NEINOS_EMBED_MODEL=operator-choice\n")

    def test_project_scope_refuses_shared_directories(self):
        shared = self.home / "Shared"
        shared.mkdir(mode=0o755)
        shared.chmod(0o755)
        with self.assertRaises(model_setup.SetupError):
            self.setup.configure_project(shared)
        self.assertFalse(self.setup.environment.exists())

    def test_valid_install_rejects_bad_replacement(self):
        fixture = b"A deliberately small test fixture."
        checksum = hashlib.sha256(fixture).hexdigest()
        self.setup.models.mkdir(parents=True, mode=0o700)
        with patch.multiple(model_setup, MODEL_SIZE=len(fixture), MODEL_SHA=checksum):
            progress = []
            self.setup.copy_model(io.BytesIO(fixture), progress.append, threading.Event())
            self.assertEqual(progress, [100])
            self.assertEqual(self.setup.weights.read_bytes(), fixture)
            self.assertEqual(self.setup.weights.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(model_setup.SetupError):
                self.setup.copy_model(io.BytesIO(b"x" * len(fixture)), progress.append, threading.Event())
            self.assertEqual(self.setup.weights.read_bytes(), fixture)
            self.assertEqual(list(self.setup.models.glob(".qwen-download-*")), [])

    def test_cancellation_keeps_previous_weight(self):
        self.setup.models.mkdir(parents=True, mode=0o700)
        self.setup.weights.write_bytes(b"previous model")
        cancelled = threading.Event()
        cancelled.set()
        with self.assertRaises(model_setup.SetupError):
            self.setup.copy_model(io.BytesIO(b"abandoned download"), lambda progress: None, cancelled)
        self.assertEqual(self.setup.weights.read_bytes(), b"previous model")
        self.assertEqual(list(self.setup.models.glob(".qwen-download-*")), [])

    def test_mode_merging_retains_private_project_and_scope(self):
        self.setup.update({"NEINOS_PROJECT_ROOT": "/opt/one project", "NEINOS_INDEX_ROOTS": "/opt/one project"})
        self.setup.update({"NEINOS_INFERENCE_MODE": "local", "NEINOS_MODEL": "configured"})
        self.assertEqual(self.setup.read(), {
            "NEINOS_PROJECT_ROOT": "/opt/one project", "NEINOS_INDEX_ROOTS": "/opt/one project",
            "NEINOS_INFERENCE_MODE": "local", "NEINOS_MODEL": "configured",
        })
        self.assertFalse(self.setup.update({"NEINOS_MODEL": "configured"}))


if __name__ == "__main__":
    unittest.main()
