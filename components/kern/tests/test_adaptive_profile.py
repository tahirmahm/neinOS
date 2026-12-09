import unittest

import adaptive_profile
from engine import evaluate
from synthesis import GRAMMAR, LIST_GRAMMAR


class AdaptiveSourceTests(unittest.TestCase):
    def source(self, formulas):
        return {"version": 1, "title": "Balance", "fields": [
            {"id": "in_width", "label": "Width", "kind": "number", "default": 4},
            {"id": "in_depth", "label": "Depth", "kind": "number", "default": 3},
        ], "outputs": [{"id": name, "label": name, "formula": f} for name, f in formulas]}

    def test_function_and_standalone_infix_sources_have_the_same_values(self):
        for f in ("divide(24, multiply(in_width,in_depth))", "24 / (in_width * in_depth)"):
            program = adaptive_profile.compile_sheet(self.source([
                ("out_scale", f), ("out_total", "add(out_scale,in_depth)")]))
            values = evaluate(program, {})
            self.assertEqual((values["out_scale"], values["out_total"]), (2, 5))
            self.assertEqual(evaluate(program, {"in_width": 8})["out_total"], 4)

    def test_lowering_rejects_missing_sources(self):
        for expr in ("add(8,3)", "multiply(in_width,in_missing)", "add(out_total,3)"):
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                adaptive_profile.compile_sheet(self.source([("out_total", expr)]))

    def test_live_operand_rules_cover_all_argument_positions(self):
        for whole, lists in ((GRAMMAR, False), (LIST_GRAMMAR, True)):
            rules = dict(line.split(" ::= ", 1) for line in adaptive_profile.grammar(whole, collections=lists).splitlines() if line)
            self.assertIn("initial-output (comma output)", rules["program"])
            self.assertIn("call-first", rules["initial-output"])
            self.assertNotIn('"out_"', rules["ref-first"])
            self.assertIn('"out_"', rules["ref-later"])
            for phase in ("first", "later"):
                self.assertIn(f"fixed comma live-{phase}", rules[f"two-{phase}"])
                self.assertIn(f"fixed comma two-{phase}", rules[f"three-{phase}"])
                self.assertEqual("unary" in rules[f"call-{phase}"], lists)
