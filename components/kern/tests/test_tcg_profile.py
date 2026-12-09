from contextlib import contextmanager, redirect_stderr
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from engine import evaluate
from models import ModelManager
import synthesis
import tcg_profile as tcg


class CompactTests(unittest.TestCase):
    def test_typed_compact_fields_references_prior_results(self):
        value = ["Route", [["Length", 5], ["Width", 3], ["Include", True]],
                 [["Area", "a*b"], ["Chosen", "select(c,r1,a)"]]]
        program = tcg.compile_sheet(value)
        self.assertEqual(evaluate(program, {"b": 4}), {"r1": 20, "r2": 20})
        self.assertEqual(evaluate(program, {"c": False})["r2"], 5)
        for malformed in (["T", [], []], ["T", [["X", 1]], [["X", "a+b"]]],
                          ["T", [["X", "text"]], [["X", "a*2"]]], None):
            with self.subTest(value=malformed), self.assertRaises(ValueError):
                tcg.compile_sheet(malformed)

    def test_packaged_profiles_default_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as h:
            path = Path(h) / "release.json"
            self.assertEqual(tcg.packaged(path), "standard")
            for value in ("standard", "compact", "adaptive", "tcg-evaluation", "tcg-standard-evaluation"):
                path.write_text(json.dumps({"synthesis_profile": value}))
                self.assertEqual(tcg.packaged(path), value)
            for invalid in ("other", [], {}, None):
                path.write_text(json.dumps({"synthesis_profile": invalid}))
                with self.assertRaises(ValueError):
                    tcg.packaged(path)
            path.unlink()
            path.symlink_to("release.json")
            with self.assertRaises(OSError):
                tcg.packaged(path)

    def test_actual_sse_chunks_and_prompt_progress_are_sanitized(self):
        packets = [
            {"choices": [], "prompt_progress": {"processed": 16, "total": 42}},
            {"choices": [{"delta": {"content": "private "}}], "timings": {"predicted_n": 1}},
            {"choices": [{"delta": {"content": "content"}, "finish_reason": "stop"}], "timings": {"predicted_n": 2}},
            {"choices": [], "usage": {"completion_tokens": 2}},
        ]
        rows = [b": heartbeat\n"] + [b"data: " + json.dumps(x).encode() + b"\n\n" for x in packets] + [b"data: [DONE]\n"]
        stats, logs = {}, io.StringIO()
        with redirect_stderr(logs):
            progress = tcg.Progress(stats)
            result = tcg.read_stream(io.BytesIO(b"".join(rows)), progress)
        self.assertEqual(result["choices"][0]["message"]["content"], "private content")
        self.assertEqual(result["choices"][0]["finish_reason"], "stop")
        self.assertEqual(progress.prompt, 16)
        self.assertEqual(progress.predicted, 2)
        self.assertNotIn("private", logs.getvalue())

    def test_stream_bounds_and_malformed_events(self):
        with redirect_stderr(io.StringIO()):
            progress = tcg.Progress({})
            for raw in (b"data: []\n", b"data: {\"choices\":[1]}\n", b"data: {\"timings\":[3]}\n",
                        b"ignored" * 8000, (b":" * 8191 + b"\n") * 129):
                with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                    tcg.read_stream(io.BytesIO(raw), progress)

    def test_interrupted_stream_is_distinct_from_token_limit(self):
        stop = b'data: {"choices":[{"finish_reason":"stop","delta":{"content":"null"}}]}\n'
        done = b"data: [DONE]\n"
        with redirect_stderr(io.StringIO()):
            for raw in (b"", stop, done):
                with self.subTest(raw=raw), self.assertRaises(tcg.InterruptedStream):
                    tcg.read_stream(io.BytesIO(raw), tcg.Progress({}))
            packet = tcg.read_stream(io.BytesIO(stop.replace(b'"stop"', b'"length"') + done), tcg.Progress({}))
            self.assertEqual(packet["choices"][0]["finish_reason"], "length")

    def test_sampler_reference_scopes_and_required_operation(self):
        for whole, lists in ((synthesis.GRAMMAR, False), (synthesis.LIST_GRAMMAR, True)):
            grammar = tcg.grammar(whole, collections=lists)
            rules = dict(line.split(" ::= ", 1) for line in grammar.splitlines() if line)
            for i in range(1, 17):
                expected = ["[a-p]"] + [f'"r{prior}"' for prior in range(1, i)]
                self.assertEqual(rules[f"ref-{i}"].split(" | "), expected)
                self.assertIn(f"operation-{i}", rules[f"result-{i}"])
                self.assertNotEqual(rules[f"operation-{i}"], f"calc-{i}")
            if lists:
                self.assertIn('"sum"', rules["list-call-1"])
                self.assertIn("calc-1", rules["list-call-1"])
                self.assertIn("number-list", rules["field"])

    def test_heartbeats_do_not_extend_stall_bound(self):
        with patch("tcg_profile.time.monotonic", return_value=0), redirect_stderr(io.StringIO()):
            progress = tcg.Progress({})
        with patch("tcg_profile.time.monotonic", return_value=301):
            progress.observe({}, "")
            self.assertTrue(progress.stalled())
            with redirect_stderr(io.StringIO()):
                progress.observe({"prompt_progress": {"processed": 8}}, "")
        with patch("tcg_profile.time.monotonic", return_value=452):
            progress.observe({"prompt_progress": {"processed": 8}}, "")
            self.assertTrue(progress.stalled())

    def test_normal_compact_and_extended_profile_use_distinct_deadlines(self):
        for profile, total in (("compact", 360), ("adaptive", 1200), ("tcg-evaluation", 1200)):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as h:
                manager = ModelManager(home=h, bundled=h)

                @contextmanager
                def verified(**limits):
                    with tempfile.TemporaryFile() as stream:
                        yield {"id": "test", "sha256": "fixture"}, stream

                @contextmanager
                def session(m, fd, stats, deadline, cancelled, diagnostics, holder):
                    self.assertAlmostEqual(deadline - start, total, delta=0.5)
                    yield "fixture"

                def send(path, route, timeout, body, progress):
                    self.assertTrue(body["stream"] and body["return_progress"])
                    if profile == "adaptive":
                        self.assertIn("root ::= program", body["grammar"])
                        source = {"version": 1, "title": "Count",
                                  "fields": [{"id": "in_birds", "label": "Birds", "kind": "number", "default": 3}],
                                  "outputs": [{"id": "out_double", "label": "Double", "formula": "in_birds+in_birds"}]}
                    else:
                        self.assertIn("root ::= sheet", body["grammar"])
                        source = ["Count", [["Birds", 3]], [["Double", "a+a"]]]
                    content = json.dumps(source)
                    return {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}

                start = synthesis.time.monotonic()
                with patch.object(tcg, "packaged", return_value=profile), patch.object(manager, "verified", verified), \
                        patch.object(synthesis, "session", session), patch.object(synthesis, "admission"), \
                        patch.object(synthesis, "request", send), redirect_stderr(io.StringIO()):
                    result = synthesis.synthesize("Double my bird count", manager=manager)
                self.assertEqual(evaluate(result, {}), {"out_double" if profile == "adaptive" else "r1": 6})
