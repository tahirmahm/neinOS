from contextlib import contextmanager
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from models import ModelManager, lock
import synthesis
from engine import validate

# This is a protocol fixture, deliberately separate from real model benchmark evidence.
OK = {"version": 1, "title": "Sample",
      "fields": [{"id": "p", "label": "Price", "kind": "number", "default": 4}],
      "outputs": [{"id": "twice", "label": "Twice", "op": "add", "args": ["p", "p"]}]}


class SynthesisTests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.manager = ModelManager(home=self.home.name, bundled=Path(self.home.name))
        self.manager.disable()

    def test_missing_model_has_no_fallback(self):
        with self.assertRaisesRegex(synthesis.SynthesisError, "disabled"):
            synthesis.synthesize("Calculate 2 and 2", manager=self.manager)

    def test_blank_or_excessive_prompt_cannot_start(self):
        for prompt in ("", " ", "界" * 400, None):
            with self.subTest(prompt=str(prompt)[:10]), self.assertRaises(synthesis.SynthesisError):
                synthesis.synthesize(prompt, manager=self.manager)

    def test_concurrent_request_cannot_load_second_model(self):
        with lock(self.manager.config / "synthesis.lock", "busy"):
            with self.assertRaisesRegex(synthesis.SynthesisError, "Another Objective"):
                synthesis.synthesize("Generate a budget", manager=self.manager)

    def test_grammar_is_sent_and_candidate_is_type_checked(self):
        def generate(path, route, timeout, body):
            self.assertEqual(route, "/v1/chat/completions")
            self.assertIn("field-value ::=", body["grammar"])
            self.assertFalse(body["chat_template_kwargs"]["enable_thinking"])
            return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(OK)}}]}

        with patch.object(synthesis, "request", side_effect=generate):
            program = synthesis.completion("socket", [], synthesis.time.monotonic() + 1, 1, synthesis.GRAMMAR, validate)
        self.assertEqual(program, OK)
        bad = {**OK, "outputs": [{"id": "twice", "label": "Twice", "op": "add", "args": ["missing", "p"]}]}
        with patch.object(synthesis, "request", return_value={"choices": [
                {"finish_reason": "stop", "message": {"content": json.dumps(bad)}}]}):
            with self.assertRaisesRegex(ValueError, "unknown"):
                synthesis.completion("socket", [], synthesis.time.monotonic() + 1, 1, synthesis.GRAMMAR, validate)

    def test_additive_formula_compiles_with_reference_to_old_result(self):
        from formula import lower
        from engine import additions, evaluate
        patch = lower({"fields": [], "outputs": [
            {"id": "out_next", "label": "Next", "formula": "twice + p * 3"}]}, OK)
        self.assertEqual(patch["fields"][0]["default"], 3)
        upgraded = additions(OK, patch)
        self.assertEqual(evaluate(upgraded, {"p": 5})["out_next"], 25)
        self.assertEqual(OK["outputs"][0]["id"], "twice")
        with self.assertRaises(ValueError):
            lower({"fields": [], "outputs": [{"id": "p", "label": "Changed", "formula": "twice + 1"}]}, OK)

    def test_patch_grammar_preserves_existing_ports_and_reserves_fresh_declarations(self):
        def generate(prompt, system, grammar, check, manager, metrics, cancelled, progress=None):
            self.assertIn("root ::= patch", grammar)
            self.assertIn('ref ::= "p" | "twice"', grammar)
            self.assertIn("in_ext1_", grammar)
            self.assertNotIn('"default":4', system)
            return check({"fields": [], "outputs": [{"id": "out_ext1_half", "label": "Half", "formula": "twice / 2"}]})

        with patch.object(synthesis, "_generate", generate):
            patch_data = synthesis.synthesize_patch("Add half the result", OK)
        self.assertEqual(patch_data["outputs"][-1]["args"][0], "twice")

    def test_formula_is_parsed_as_a_closed_bounded_language(self):
        from formula import lower
        for expr in ("p and p", "p.__class__", "sum([p, p])", "p ** 7", "unknown + p", "4 * 3",
                     "select(p, p, p)", "x" * 513, "abs(p)", "p / True"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                lower({"fields": [], "outputs": [{"id": "out_new", "label": "Test", "formula": expr}]}, OK)

    def test_only_one_validation_retry(self):
        @contextmanager
        def verified(**limits):
            with tempfile.TemporaryFile() as stream:
                yield {"id": "fixture", "sha256": "fixture"}, stream

        @contextmanager
        def session(*args):
            yield "fixture"

        with patch.object(self.manager, "verified", verified), patch.object(synthesis, "session", session), \
                patch.object(synthesis, "admission"), patch.object(synthesis, "completion", side_effect=ValueError("invalid")) as complete:
            with self.assertRaisesRegex(synthesis.SynthesisError, "two invalid"):
                synthesis.synthesize("a budget", manager=self.manager)
        self.assertEqual(complete.call_count, 2)

    def test_model_may_decline_an_unsupported_request(self):
        with patch.object(synthesis, "request", return_value={"choices": [
                {"finish_reason": "stop", "message": {"content": "null"}}]}):
            with self.assertRaisesRegex(synthesis.SynthesisError, "outside"):
                synthesis.completion("socket", [], synthesis.time.monotonic() + 1, 1, synthesis.GRAMMAR, validate)


if __name__ == "__main__":
    unittest.main()
