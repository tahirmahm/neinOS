from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import sandbox
from store import RevisionConflict, Store
from test_semantic_engine import field, output


def formula(title, args, op, result):
    return {"version": 1, "title": title,
            "fields": [field(name, "number", value) for name, value in args],
            "outputs": [output(result, op, *(name for name, _ in args))]}


class CapabilityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "db"
        self.store = Store(self.path)
        self.sheet = formula("Sheet size", [("long", 6), ("short", 4)], "multiply", "area")
        self.ink = formula("Ink budget", [("coverage", 1), ("rate", 3)], "multiply", "ink")

    def test_bounded_literal_title_search(self):
        for title in ("Résumé 90%", "résumé_final", "Print"):
            self.store.create(title, {**self.sheet, "title": title})
        self.assertEqual(len(self.store.search("RÉSUMÉ", 1)), 1)
        self.assertEqual([x["title"] for x in self.store.search("%")], ["Résumé 90%"])
        self.assertEqual([x["title"] for x in self.store.search("_")], ["résumé_final"])
        with self.assertRaises(ValueError):
            self.store.search("", 99)

    def test_patch_immutable_history_preserves_edits_across_rollback_and_forward(self):
        one = self.store.create("Compute sheet size", self.sheet, {"long": 7})
        ext = {"fields": [field("copies", "number", 3)], "outputs": [output("batch", "multiply", "area", "copies")]}
        two = self.store.apply_patch(one["id"], ext, 1)
        self.assertEqual(two["values"], {"long": 7, "short": 4, "copies": 3})
        self.assertEqual(two["results"], {"area": 28, "batch": 84})
        self.assertEqual(two["trace"]["recomputed"], ["batch"])
        self.assertEqual(two["capability"]["version"], 2)
        two = self.store.update(one["id"], {"short": 2, "copies": 9}, 2)
        old = self.store.rollback(one["id"], 1, 3)
        self.assertEqual(old["capability"], one["capability"])
        self.assertEqual(old["values"], {"long": 7, "short": 2})
        self.assertEqual(old["results"], {"area": 14})
        self.assertEqual(old["revision"], 4)
        later = Store(self.path).rollback(old["id"], 2, 4)
        self.assertEqual(later["capability"], two["capability"])
        self.assertEqual(later["values"], two["values"])
        self.assertEqual(later["results"], two["results"])
        self.assertEqual([x["version"] for x in self.store.versions(old["id"])], [2, 1])
        with self.assertRaises(RevisionConflict):
            self.store.apply_patch(old["id"], ext, 1)

    def test_extension_saves_reviewed_input_values_atomically(self):
        one = self.store.create("Compute sheet size", self.sheet)
        ext = {"fields": [field("copies", "number", 3)], "outputs": [output("batch", "multiply", "area", "copies")]}
        done = self.store.apply_patch(one["id"], ext, 1, {"long": 11, "copies": 2})
        self.assertEqual(done["values"], {"long": 11, "short": 4, "copies": 2})
        self.assertEqual(done["results"], {"area": 44, "batch": 88})

    def test_failed_patch_keeps_inputs_and_does_not_consume_version(self):
        one = self.store.create("Sheet", self.sheet)
        for candidate in (
            {"fields": [], "outputs": []},
            {"fields": [], "outputs": [output("area", "add", "long", "short")]},
            {"fields": [], "outputs": [output("new", "concat", "area", "long")]},
            {"fields": [], "outputs": [output("new", "add", "long", "invalid")]},
            {"fields": [field("zero", "number", 0)], "outputs": [output("bad", "divide", "area", "zero")]},
        ):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                self.store.apply_patch(one["id"], candidate, 1)
        self.assertEqual(self.store.get(one["id"]), one)
        self.assertEqual(len(self.store.versions(one["id"])), 1)

    def test_discovery_and_pinned_executable_contribution_to_another_task(self):
        size = self.store.create("Sheet size", self.sheet)
        ink = self.store.create("Use available ink", self.ink)
        kinds = self.store.lookup(input_kind="number", output_kind="number")
        self.assertEqual({match["id"] for match in kinds}, {size["id"], ink["id"]})
        self.assertEqual(self.store.lookup(output_kind="boolean"), [])
        self.assertTrue(all(match["version"] == 1 for match in kinds))
        edge = {"from_objective": size["id"], "output": "area", "to_objective": ink["id"], "field": "coverage"}
        job = self.store.compose("Print run consumption", [ink["id"], size["id"]], links=[edge])
        sources = {s["id"]: s for s in job["provenance"]["sources"]}
        sheet_ports = sources[size["id"]]["nodes"]
        ink_ports = sources[ink["id"]]["nodes"]
        self.assertEqual(ink_ports["coverage"], sheet_ports["area"])
        self.assertNotIn(ink_ports["coverage"], job["values"])
        self.assertEqual(job["results"][ink_ports["ink"]], 6*4*3)
        self.assertEqual(job["trace"]["shared"][sheet_ports["area"]]["producer"], size["id"])
        self.assertEqual(job["trace"]["recomputed"], [ink_ports["ink"]])
        self.assertEqual(sources[size["id"]]["capability"], size["capability"])
        self.store.apply_patch(size["id"], {"fields": [], "outputs": [output("new", "add", "area", "long")]}, 1)
        changed = self.store.update(job["id"], {sheet_ports["long"]: 10}, 1)
        self.assertEqual(changed["results"][ink_ports["ink"]], 10*4*3)
        self.assertEqual(changed["provenance"]["sources"], job["provenance"]["sources"])

    def test_invalid_links_rejected_without_new_records(self):
        a = self.store.create("Sheet", self.sheet)
        b = self.store.create("Ink", self.ink)
        forward = {"from_objective": a["id"], "output": "area", "to_objective": b["id"], "field": "coverage"}
        backward = {"from_objective": b["id"], "output": "ink", "to_objective": a["id"], "field": "long"}
        c = self.store.create("Label", {"version": 1, "title": "Label",
                              "fields": [field("label", "text", "flyer")],
                              "outputs": [output("double", "concat", "label", "label")]})
        for links in ([forward, backward], [forward, forward], [{**forward, "output": "bogus"}],
                      [{**forward, "to_objective": c["id"], "field": "label"}]):
            with self.subTest(links=links), self.assertRaises(ValueError):
                self.store.compose("Invalid", [a["id"], b["id"], c["id"]], links)
        self.assertEqual(len(self.store.list()), 3)

    def test_durable_node_cache_has_measured_zero_dispatch_and_exact_order(self):
        a = self.store.create("Calculate dimensions", self.sheet)
        renamed = formula("Panels", [("depth", 6), ("height", 4)], "multiply", "face")
        with patch.object(sandbox, "run", side_effect=AssertionError("cache hit dispatched")):
            b = Store(self.path).create("Size of display panels", renamed)
        self.assertEqual(b["trace"]["dispatches"], 0)
        self.assertEqual(b["trace"]["shared"]["face"], {"producer": a["id"], "revision": 1})
        self.assertEqual(b["results"]["face"], 24)
        with patch.object(sandbox, "run", wraps=sandbox.run) as worker:
            ordered = self.store.create("Accumulate", formula("Ordered", [("a", 4), ("b", 6)], "multiply", "x"))
        self.assertEqual(ordered["trace"]["dispatches"], worker.call_count)
        self.assertEqual(worker.call_count, 1)
        self.assertFalse(ordered["trace"]["shared"])

    def test_equal_observations_distinct_generations_and_no_managed_cache_leak(self):
        a = self.store.create("Tracking", self.sheet)
        rec = self.store._prepare_update(a, {"long": 20}, dispatch=sandbox.run,
                                         field_versions={"long": ["document", 2, "width"]})
        rec["managed_sources"] = True
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self.store._publish(db, rec, 1)
        second = self.store._prepare_update(rec, {"long": 20}, dispatch=sandbox.run,
                                            field_versions={"long": ["document", 3, "width"]})
        self.assertEqual(second["results"], {"area": 80})
        self.assertEqual(second["trace"]["recomputed"], ["area"])
        self.assertNotEqual(second["provenance"]["nodes"]["area"]["validity_sha256"],
                            rec["provenance"]["nodes"]["area"]["validity_sha256"])
        new = self.store.create("Manual estimate", self.sheet, {"long": 20})
        self.assertEqual(new["trace"]["dispatches"], 1)
        self.assertFalse(new["trace"]["shared"])
        self.assertEqual([x["id"] for x in self.store.lookup()], [new["id"]])
        with self.assertRaisesRegex(ValueError, "managed source"):
            self.store.compose("Copied data", [a["id"], new["id"]])

    def test_pre_registry_record_migrates_with_its_prior_data(self):
        made = self.store.create("Existing estimate", self.sheet, {"long": 13})
        old = {key: value for key, value in made.items() if key != "capability"}
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM capability_version")
            db.execute("DELETE FROM capability_state")
            db.execute("UPDATE objective SET title=?,revision=?,updated_at=?,record=?,sha256=? WHERE id=?",
                       self.store._stored(old))
        migrated = Store(self.path).get(old["id"])
        self.assertEqual(migrated, made)
        self.assertEqual(self.store.versions(old["id"])[0]["version"], 1)

    def test_corrupt_shared_result_fails_before_publication(self):
        first = self.store.create("Existing", self.sheet)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE literal_node_result SET value=?", (b"99",))
        with self.assertRaisesRegex(ValueError, "shared result checksum"):
            self.store.create("Second", self.sheet)
        self.assertEqual([r["id"] for r in self.store.list()], [first["id"]])
