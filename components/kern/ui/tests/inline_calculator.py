"""Native Searchlight arithmetic, clipboard and file-search routing without a model."""
import os
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QInputMethodEvent
from native_workspace import click, find, load, QGuiApplication, QTest, Qt, wait
from calculator import inline_answer


class CalculatorTests(unittest.TestCase):
    def test_native_entry_and_clipboard(self):
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"XDG_DATA_HOME": state}):
            app = QGuiApplication.instance() or QGuiApplication([])
            engine, bridge = load(app)
            window = engine.rootObjects()[0]
            root = window.contentItem()
            wait(app, lambda: window.isExposed() and find(root, "commandInput"), "command field")
            entry = find(root, "commandInput")

            def enter(text):
                entry.forceActiveFocus()
                QTest.keyClick(window, Qt.Key_A, Qt.ControlModifier)
                event = QInputMethodEvent()
                event.setCommitString(text)
                QCoreApplication.sendEvent(entry, event)
                wait(app, lambda: entry.property("text") == text, "native text entry")

            with patch("synthesis.synthesize", side_effect=AssertionError("unexpected inference")) as model:
                enter("calculate 18% of 42,000")
                result = find(root, "inlineAnswer")
                self.assertEqual(result.property("text"), "7,560")
                app.clipboard().clear()
                QTest.keyClick(window, Qt.Key_Return)
                self.assertTrue(find(root, "copyInlineAnswer").hasActiveFocus())
                self.assertEqual(app.clipboard().text(), "7560")
                for query, answer in [("(39.8 - 1.4) ÷ 3.2", "12"), ("7.5% of (1200 + 80)", "96")]:
                    enter(query)
                    self.assertEqual(result.property("text"), answer)
                enter("12 ÷ 0")
                self.assertIn("Division by zero", result.property("text"))
                self.assertFalse(find(root, "copyInlineAnswer").isVisible())
                click(window, find(root, "findCalculationInFiles"))
                self.assertFalse(result.isVisible())
                self.assertEqual(bridge.search.answer, {})
                enter("7 + 4")
                self.assertEqual(bridge.search.answer, {}, "Numeric search must remain in Files mode")
                self.assertEqual(bridge.page, "command")
                model.assert_not_called()
            window.close()

    def test_ranges_and_searches(self):
        for query in ["budget Q4", "Generate a projection for 5 + 2 units", "2026-12-09", "-42", "report 2.5.md"]:
            self.assertEqual(inline_answer(query), {})
        for query in ["3**100", "(" * 12 + "3+4" + ")" * 12, "123,45+6", "5 +", "2*" * 45 + "1"]:
            self.assertIn("error", inline_answer(query))
        self.assertEqual(inline_answer("2/(5%)")["value"], "40")
        self.assertTrue(inline_answer("what is 1/3?")["rounded"])


if __name__ == "__main__":
    unittest.main()
