import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from engine import MAX_INTEGER, MAX_LIST_ITEMS
from formula import lower
import sandbox
from store import Store
import synthesis
import tcg_profile


def source():
    return {"version": 1, "title": "Sample readings",
            "fields": [{"id": "in_readings", "label": "Readings", "kind": "number_list", "default": [-2, 0, 3.5, 6]},
                       {"id": "in_gain", "label": "Gain", "kind": "number", "default": 2},
                       {"id": "in_floor", "label": "Floor", "kind": "number", "default": 3}],
            "outputs": [{"id": "out_scaled", "label": "Scaled", "formula": "scale(in_readings,in_gain)"},
                        {"id": "out_keep", "label": "Accepted", "formula": "filter_at_least(out_scaled,in_floor)"},
                        {"id": "out_avg", "label": "Average accepted", "formula": "mean(out_keep)"},
                        {"id": "out_sum", "label": "Total", "formula": "sum(in_readings)"},
                        {"id": "out_count", "label": "Count", "formula": "count(in_readings)"}]}


class ListTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "library.db"
        self.store = Store(self.path)

    def test_plain_collection_noun_with_bounded_numeric_json(self):
        for prompt in ('Edit a list called "Changes" beginning at [2,-4,1.5].',
                       'Use an array of measurements [9e-2, 4].', 'Update the series [].'):
            with self.subTest(prompt=prompt):
                self.assertTrue(synthesis._want_lists(prompt, None))
                self.assertFalse(synthesis._want_lists(prompt, False))
        for prompt in ('Show weather with [3,5].', 'Edit a list of names ["red","blue"].',
                       'Edit the series [true,0].', 'Display a nested array [[2,3]].',
                       'Update this array [NaN].', 'Sort the array [' + ','.join(['1']*33) + '].'):
            with self.subTest(prompt=prompt):
                self.assertFalse(synthesis._want_lists(prompt, None))

    def test_isolated_program_and_scalar_arithmetic_bounds(self):
        p = lower(source())
        expected = {"out_scaled": [-4, 0, 7.0, 12], "out_keep": [7.0, 12], "out_avg": 9.5,
                    "out_sum": 7.5, "out_count": 4}
        self.assertEqual(sandbox.run(p, {}), expected)
        p["outputs"] = [{"id": "out_avg", "label": "Average", "op": "mean", "args": ["in_readings"]}]
        for values, expected in (([1e308, 1e308], 1e308), ([5e-324, 5e-324], 5e-324),
                                 ([1e308, 3, -1e308], 1), ([MAX_INTEGER, MAX_INTEGER], MAX_INTEGER)):
            with self.subTest(values=values):
                self.assertEqual(sandbox.run(p, {"in_readings": values})["out_avg"], expected)
        p["outputs"][0]["op"] = "sum"
        self.assertEqual(sandbox.run(p, {"in_readings": []})["out_avg"], 0)
        self.assertEqual(sandbox.run(p, {"in_readings": [1e308, 3, -1e308]})["out_avg"], 3)
        for values in ([1e308, 1e308], [MAX_INTEGER, 1]):
            with self.assertRaises(ValueError):
                sandbox.run(p, {"in_readings": values})
        p["outputs"][0]["op"] = "count"
        self.assertEqual(sandbox.run(p, {"in_readings": list(range(MAX_LIST_ITEMS))})["out_avg"], MAX_LIST_ITEMS)

    def test_arity_types_and_resource_violations_preserve_prior_revision(self):
        saved = self.store.create("Measure readings", lower(source()))
        for value in ([], [0], [1]*33, [True], [None], [math.nan], [math.inf], ["5"], [[5]], 5, "5",
                      [MAX_INTEGER+1], [1e308]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.store.update(saved["id"], {"in_readings": value}, 1)
        self.assertEqual(saved, self.store.get(saved["id"]))
        for expr in ("in_readings * in_gain", "count(in_gain)", "sum(in_readings, in_gain)",
                     "mean([x for x in in_readings])", "in_readings[0]", "scale(in_gain,in_readings)",
                     "filter_at_least(in_readings,in_readings)", "sum([in_gain,in_floor])"):
            candidate = source()
            candidate["outputs"][0]["formula"] = expr
            with self.subTest(expr=expr), self.assertRaises(ValueError):
                lower(candidate)
        bad = source()
        bad["fields"][0]["default"] = [True]
        with self.assertRaises(ValueError):
            lower(bad)

    def test_list_boundary_in_incremental_graph_and_restart(self):
        saved = self.store.create("Measure readings", lower(source()))
        with patch.object(sandbox, "run", wraps=sandbox.run) as worker:
            edited = self.store.update(saved["id"], {"in_floor": 8}, 1)
        subset, boundary = worker.call_args.args
        self.assertEqual({node["id"] for node in subset["outputs"]}, {"out_keep", "out_avg"})
        self.assertEqual(boundary["out_scaled"], [-4, 0, 7, 12])
        self.assertEqual(edited["results"]["out_avg"], 12)
        reopened = Store(self.path).get(saved["id"])
        self.assertEqual(reopened, edited)
        self.assertEqual([x["id"] for x in self.store.lookup(input_kind="number_list")], [saved["id"]])

    def test_composed_collection_is_pinned_and_shared_by_exact_content(self):
        source_record = self.store.create("Measure readings", lower(source()))
        consumer = {"version": 1, "title": "Shipment volume",
                    "fields": [{"id": "pieces", "label": "Pieces", "kind": "number_list", "default": [3]}],
                    "outputs": [{"id": "total", "label": "Total", "op": "sum", "args": ["pieces"]}]}
        target = self.store.create("Package values", consumer)
        combined = self.store.compose("Shipment from accepted readings", [source_record["id"], target["id"]], [
            {"from_objective": source_record["id"], "output": "out_keep", "to_objective": target["id"], "field": "pieces"}])
        src, dst = combined["provenance"]["sources"]
        self.assertEqual(dst["nodes"]["pieces"], src["nodes"]["out_keep"])
        self.assertEqual(combined["results"][dst["nodes"]["total"]], 19)
        changed = self.store.update(combined["id"], {src["nodes"]["in_readings"]: [9, 2]}, 1)
        self.assertEqual(changed["results"][dst["nodes"]["total"]], 22)
        clone = self.store.create("Readings replay", lower(source()))
        self.assertEqual(clone["trace"]["dispatches"], 0)
        self.assertEqual(len(clone["trace"]["shared"]), 5)

    def test_user_list_mutation_during_dispatch_cannot_change_published_snapshot(self):
        saved = self.store.create("Measure readings", lower(source()))
        original_run = sandbox.run
        submitted = [10, 4]

        def mutate_then_evaluate(program, values):
            submitted[:] = [999]
            return original_run(program, values)

        with patch.object(sandbox, "run", side_effect=mutate_then_evaluate):
            edited = self.store.update(saved["id"], {"in_readings": submitted}, 1)
        self.assertEqual(edited["values"]["in_readings"], [10, 4])
        self.assertEqual(edited["results"]["out_sum"], 14)

    def test_addition_to_precollection_scalar_objective_and_rollback(self):
        # This is the stable SIS v1 scalar record shape, before list support.
        scalar = {"version": 1, "title": "Days",
                  "fields": [{"id": "n", "label": "Days", "kind": "number", "default": 5}],
                  "outputs": [{"id": "twice", "label": "Twice", "op": "add", "args": ["n", "n"]}]}
        original = self.store.create("Count days", scalar, {"n": 7})
        extra = {"fields": [source()["fields"][0]], "outputs": [
            {"id": "bonus", "label": "Bonus", "formula": "sum(in_readings) + twice"}]}
        patch_data = lower(extra, scalar)
        extended = self.store.apply_patch(original["id"], patch_data, 1)
        self.assertEqual(extended["results"]["bonus"], 21.5)
        back = Store(self.path).rollback(original["id"], 1, 2)
        self.assertEqual(back["program"], original["program"])
        self.assertEqual(back["values"], {"n": 7})
        self.assertEqual(back["results"], {"twice": 14})

    def test_opt_in_profile_and_closed_compact_syntax(self):
        seen = []

        def inspect(prompt, system, grammar, check, manager, metrics, cancelled, progress=None):
            seen.append((system, grammar))
            return check(source())

        with patch.object(synthesis, "_generate", inspect):
            with self.assertRaises(ValueError):
                synthesis.synthesize("Measure these readings")
            standard = synthesis.synthesize("Measure these readings", collections=True)
            self.assertEqual(synthesis.synthesize("Summarize a list of numbers"), standard)
        self.assertEqual(seen[0], (synthesis.SYSTEM, synthesis.GRAMMAR))
        self.assertIn("number-list ::=", seen[1][1])
        self.assertEqual(seen[1], seen[2])
        positional = ["Samples", [["Readings", [6, 8, 1]], ["Floor", 6]], [["Cut", "filter_at_least(a,b)"],
                      ["Midpoint", "mean(r1)"]]]
        with self.assertRaises(ValueError):
            tcg_profile.compile_sheet(positional)
        compact = tcg_profile.compile_sheet(positional, collections=True)
        self.assertEqual(sandbox.run(compact, {}), {"r1": [6, 8], "r2": 7})
        self.assertIn("(number-list | number | string", tcg_profile.grammar(synthesis.LIST_GRAMMAR, collections=True))
        self.assertNotIn("number-list", tcg_profile.grammar(synthesis.GRAMMAR))

    def test_list_patch_selects_grammar_with_original_ports(self):
        p = lower(source())

        def inspect(prompt, system, grammar, check, manager, metrics, cancelled, progress=None):
            self.assertIn("root ::= patch", grammar)
            self.assertIn("number-list ::=", grammar)
            self.assertIn('"in_readings"', grammar)
            return check({"fields": [], "outputs": [{"id": "out_new", "label": "New", "formula": "sum(out_keep)"}]})

        with patch.object(synthesis, "_generate", inspect):
            extra = synthesis.synthesize_patch("Total the accepted readings", p)
        self.assertEqual(extra["outputs"][0]["op"], "sum")
