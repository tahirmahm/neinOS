"""Saved report readiness at the backend dispatch boundary."""

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication
from PySide6.QtTest import QTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import launch  # noqa: E402


class ReportReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        environment = patch.dict(os.environ, XDG_DATA_HOME=str(self.root / "data"),
                                 XDG_CONFIG_HOME=str(self.root / "config"))
        environment.start()
        self.addCleanup(environment.stop)
        self.workspace = launch.Workspace()
        self.addCleanup(self.workspace.shutdown)
        invoke = patch.object(self.workspace, "invoke")
        self.invoke = invoke.start()
        self.addCleanup(invoke.stop)
        self.assertTrue(self.workspace.saveWorkflow("", "Report", "report", [], "Review the scope", "report.md"))
        self.report_key = self.workspace.view["activeWorkflow"]

    def test_selected_model_is_ready_before_report_submission(self):
        entered, ready = threading.Event(), threading.Event()

        def readiness():
            entered.set()
            ready.wait(timeout=5)
            return ""

        with patch.object(launch, "report_model_readiness", side_effect=readiness) as prepare:
            try:
                self.workspace.runWorkflow(self.report_key, "fresh.md")
                self.assertTrue(entered.wait(timeout=2))
                self.assertTrue(self.workspace.view["busy"])
                self.invoke.assert_not_called()
                self.workspace.runWorkflow(self.report_key, "duplicate.md")
                self.assertEqual(prepare.call_count, 1)
            finally:
                ready.set()
            for _ in range(100):
                if self.invoke.called:
                    break
                QTest.qWait(20)
        self.invoke.assert_called_once()
        method, params, _ = self.invoke.call_args.args
        self.assertEqual((method, params), ("agents.start", {"objective": "Review the scope", "output": "fresh.md"}))

    def test_missing_model_reports_setup_failure_without_starting_agent(self):
        model_path = self.root / "intelligence/model_setup.py"
        model_path.parent.mkdir()
        model_path.write_text('''
class SetupError(Exception):
    pass
class ModelSetup:
    def ensure_ready(self):
        raise SetupError("Install the Qwen model before starting it.")
''')
        with patch.object(launch, "__file__", str(self.root / "workflows/launch.py")):
            self.workspace.runWorkflow(self.report_key, "")
            for _ in range(100):
                if not self.workspace.view["busy"]:
                    break
                QTest.qWait(20)
        self.assertEqual(self.workspace.view["message"], "Install the Qwen model before starting it.")
        self.assertEqual(self.workspace.view["tone"], "error")
        self.invoke.assert_not_called()

    def test_deterministic_workflow_does_not_prepare_model(self):
        self.assertTrue(self.workspace.saveWorkflow("", "Check", "offline", [{"kind": "check"}], "", ""))
        with patch.object(launch, "report_model_readiness") as prepare:
            self.workspace.runWorkflow(self.workspace.view["activeWorkflow"], "")
        prepare.assert_not_called()
        self.assertEqual(self.invoke.call_args.args[0], "workflow.submit")


class ReportLogTests(unittest.TestCase):
    def test_timeout_details_recommend_a_shorter_request(self):
        guidance = "The local model took too long to prepare the report. Try a shorter request."
        for detail in ("document execution timed out", guidance):
            with self.subTest(detail=detail):
                self.assertEqual(launch.render_logs({"state": "failed", "detail": detail}, "agent", {}), [guidance])

    def test_provider_failure_still_recommends_intelligence_setup(self):
        self.assertEqual(
            launch.render_logs({"state": "failed", "detail": "local provider did not respond"}, "agent", {}),
            ["Check the local model in Intelligence and try again."],
        )


if __name__ == "__main__":
    unittest.main()
