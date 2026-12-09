from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

import engine
import sandbox
from store import RevisionConflict, Store
from test_semantic_engine import field, output, stage_program
import vektor


class ObjectiveTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "objectives.sqlite3"
        self.store = Store(self.path)

    def test_published_revisions_keep_canonical_bytes_across_restart(self):
        first = self.store.create("Run the rehearsal desk", stage_program())
        second = self.store.update(first["id"], {"minutes": 17}, 1)
        with patch.object(sandbox, "run", side_effect=AssertionError("unexpected work")):
            reopened = Store(self.path)
            self.assertEqual(reopened.revision_receipts(first["id"]), [
                {"revision": r["revision"], "sha256": vektor.digest(r)} for r in (second, first)
            ])
            with reopened._connect() as db:
                rows = db.execute("SELECT record FROM objective_snapshot ORDER BY revision")
                self.assertEqual([row[0] for row in rows], [vektor.encode(first), vektor.encode(second)])
            self.assertEqual(reopened.get(first["id"]), second)

    def test_publication_conflict_cannot_leave_an_archived_revision(self):
        saved = self.store.create("Record a rehearsal", stage_program())
        with patch.object(self.store, "_archive", side_effect=ValueError("archive unavailable")):
            with self.assertRaisesRegex(ValueError, "archive unavailable"):
                self.store.update(saved["id"], {"minutes": 17}, 1)
        self.assertEqual(self.store.get(saved["id"]), saved)
        self.assertEqual(len(self.store.revision_receipts(saved["id"])), 1)

    def test_only_available_legacy_bytes_get_migrated(self):
        saved = self.store.create("Record a rehearsal", stage_program())
        current = self.store.update(saved["id"], {"minutes": 3}, 1)
        with self.store._connect() as db:
            db.execute("DROP TABLE objective_snapshot")
        opened = Store(self.path)
        self.assertEqual(opened.revision_receipts(saved["id"]),
                         [{"revision": 2, "sha256": vektor.digest(current)}])
        with opened._connect() as db:
            db.execute("UPDATE objective_snapshot SET record=?", (b"{}",))
        with self.assertRaisesRegex(ValueError, "checksum"):
            opened.get(saved["id"])

    def test_patch_executes_only_affected_outputs(self):
        saved = self.store.create("Estimate the running time of a rehearsal", stage_program())
        real_run = sandbox.run
        with patch.object(sandbox, "run", wraps=real_run) as worker:
            edited = self.store.update(saved["id"], {"rehearsing": False}, saved["revision"])
        worker.assert_called_once()
        subset, boundary = worker.call_args.args
        self.assertEqual([o["id"] for o in subset["outputs"]], ["display"])
        self.assertEqual(boundary, {"location": "Stage B", "prefix": "Stage ", "rehearsing": False})
        self.assertEqual(edited["results"], engine.evaluate(edited["program"], edited["values"]))
        self.assertEqual(edited["trace"]["recomputed"], ["display"])
        self.assertEqual(set(edited["trace"]["reused"]), {"running", "double", "matches", "location"})
        self.assertEqual(edited["provenance"]["nodes"]["running"], saved["provenance"]["nodes"]["running"])
        self.assertEqual(edited["provenance"]["nodes"]["display"]["evaluated_revision"], 2)
        with patch.object(sandbox, "run", side_effect=AssertionError("unexpected work")):
            same = self.store.update(saved["id"], edited["values"], 2)
        self.assertEqual(same, edited)
        with self.assertRaises(RevisionConflict):
            self.store.update(saved["id"], {}, 1)

    def test_upstream_change_invalidates_even_if_value_is_equal(self):
        p = stage_program()
        p["outputs"] = [output("unchanged", "subtract", "minutes", "minutes"),
                        output("tail", "add", "unchanged", "interval"),
                        output("other", "concat", "prefix", "stage")]
        saved = self.store.create("Track elapsed intervals", p)
        edited = self.store.update(saved["id"], {"minutes": 5}, 1)
        self.assertEqual(saved["results"], edited["results"])
        self.assertEqual(edited["trace"], {"changed_fields": ["minutes"],
                                          "recomputed": ["unchanged", "tail"], "reused": ["other"],
                                          "shared": {}, "dispatches": 1})
        old, new = (entry["provenance"]["nodes"]["tail"] for entry in (saved, edited))
        self.assertEqual(old["value_sha256"], new["value_sha256"])
        self.assertNotEqual(old["validity_sha256"], new["validity_sha256"])

    def test_restart_in_fresh_process_and_edit_with_no_model(self):
        p = stage_program()
        saved = self.store.create("Run the rehearsal desk", p)
        previous = self.store.update(saved["id"], {"stage": "Riverside"}, 1)
        script = """
import json, sys
from unittest.mock import patch
from store import Store
sys.modules['synthesis'] = None
s = Store(sys.argv[1])
with patch('sandbox.run', side_effect=AssertionError('reopen evaluated')):
    r = s.get(sys.argv[2])
    listing = s.list()
edited = s.update(r['id'], {'minutes': 4}, r['revision'])
print(json.dumps([r,listing,edited]))
"""
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
        child = subprocess.run([sys.executable, "-c", script, str(self.path), saved["id"]],
                               env=env, capture_output=True, text=True, timeout=15, check=True)
        record, listing, edited = json.loads(child.stdout)
        self.assertEqual(record, previous)
        self.assertEqual(listing[0]["id"], record["id"])
        self.assertEqual(edited["revision"], 3)
        self.assertEqual(edited["results"]["running"], 12)
        self.assertEqual(edited["results"]["display"], "Stage Riverside")
        self.assertEqual(self.store.get(saved["id"]), edited)
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_validation_arithmetic_and_worker_failures_preserve_snapshot(self):
        p = stage_program()
        p["outputs"].append(output("ratio", "divide", "minutes", "interval"))
        saved = self.store.create("Calculate the ratio", p)
        with self.assertRaises(ValueError):
            self.store.update(saved["id"], {"interval": 0}, 1)
        with self.assertRaises(ValueError):
            self.store.update(saved["id"], {"unknown": "bogus"}, 1)
        with patch.object(sandbox, "run", return_value={"display": 1}), self.assertRaises(ValueError):
            self.store.update(saved["id"], {"rehearsing": False}, 1)
        with patch.object(sandbox, "run", side_effect=ValueError("isolation unavailable")):
            with self.assertRaises(ValueError):
                self.store.update(saved["id"], {"minutes": 1}, 1)
            with self.assertRaises(ValueError):
                self.store.create("Another calculation", p, {"minutes": 77})
        self.assertEqual(self.store.get(saved["id"]), saved)
        self.assertEqual(len(self.store.list()), 1)
        p["outputs"][0]["op"] = "invalid"
        with self.assertRaises(ValueError):
            self.store.create("Invalid candidate", p)

    def test_composition_snapshots_even_with_long_colliding_names(self):
        name = "a"*31
        p = {"version": 1, "title": "Original",
             "fields": [field(name+"x", "number", 3), field(name+"y", "number", 4)],
             "outputs": [output("total", "multiply", name+"x", name+"y")]}
        left = self.store.create("First", p)
        right = self.store.create("Second", p)
        right = self.store.update(right["id"], {name+"x": 7}, 1)
        combined = self.store.compose("Paired estimates", [left["id"], right["id"]])
        sources = combined["provenance"]["sources"]
        self.assertEqual([(s["id"], s["revision"]) for s in sources], [(left["id"], 1), (right["id"], 2)])
        self.assertEqual(sources[1]["snapshot_sha256"], vektor.digest(right))
        self.assertEqual([combined["results"][s["nodes"]["total"]] for s in sources], [12, 28])
        self.store.update(right["id"], {name+"x": 0}, 2)
        self.assertEqual(Store(self.path).get(combined["id"]), combined)
        modified = self.store.update(combined["id"], {sources[0]["nodes"][name+"y"]: 10}, 1)
        self.assertEqual([modified["results"][s["nodes"]["total"]] for s in sources], [30, 28])
        self.assertEqual(self.store.get(left["id"]), left)
        with self.assertRaises(ValueError):
            self.store.compose("Duplicate", [left["id"], left["id"]])

    def test_over_budget_composition_does_not_create_partial_objective(self):
        p = stage_program()
        p["outputs"] = [output("out"+str(i), "add", "minutes", "interval") for i in range(30)]
        left = self.store.create("First", p)
        right = self.store.create("Second", p)
        with self.assertRaisesRegex(ValueError, "node budget"):
            self.store.compose("Too large", [left["id"], right["id"]])
        self.assertEqual(len(self.store.list()), 2)

    def test_changed_evaluator_rebuilds_cached_nodes_once(self):
        saved = self.store.create("Run the rehearsal desk", stage_program())
        with patch.object(vektor, "EVALUATOR", "test-new-evaluator"):
            rebuilt = self.store.get(saved["id"])
            self.assertEqual(rebuilt["trace"]["reused"], [])
            self.assertEqual(rebuilt["results"], saved["results"])
            self.assertEqual(rebuilt["revision"], 2)
            with patch.object(sandbox, "run", side_effect=AssertionError("unexpected work")):
                self.assertEqual(self.store.get(saved["id"]), rebuilt)

    def test_corrupt_snapshot_rejected_before_reuse(self):
        saved = self.store.create("Run the rehearsal desk", stage_program())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE objective SET record=?", (b"{}",))
        with patch.object(sandbox, "run", side_effect=AssertionError("unexpected work")):
            with self.assertRaisesRegex(ValueError, "checksum"):
                self.store.get(saved["id"])
            with self.assertRaisesRegex(ValueError, "checksum"):
                self.store.update(saved["id"], {"minutes": 9}, 1)

    def test_two_writers_from_same_revision_only_one_commits(self):
        saved = self.store.create("Run the rehearsal desk", stage_program())
        barrier = threading.Barrier(2)
        real_run = sandbox.run

        def simultaneous_run(program, values):
            barrier.wait(timeout=10)
            return real_run(program, values)

        def edit(minutes):
            return Store(self.path).update(saved["id"], {"minutes": minutes}, 1)

        with patch.object(sandbox, "run", side_effect=simultaneous_run), ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(edit, value) for value in (3, 7)]
        successes = [f.result() for f in futures if f.exception() is None]
        self.assertEqual(len(successes), 1)
        self.assertEqual(sum(isinstance(f.exception(), RevisionConflict) for f in futures), 1)
        winner = self.store.get(saved["id"])
        self.assertEqual(winner, successes[0])
        self.assertEqual(winner["results"], engine.evaluate(winner["program"], winner["values"]))

    def test_source_edit_during_composition_fences_publication(self):
        left = self.store.create("First", stage_program())
        right = self.store.create("Second", stage_program())
        real_insert = self.store._insert

        def intervene(record, sources):
            Store(self.path).update(right["id"], {"minutes": 2}, 1)
            return real_insert(record, sources)

        with patch.object(self.store, "_insert", side_effect=intervene), self.assertRaises(RevisionConflict):
            self.store.compose("Pair", [left["id"], right["id"]])
        self.assertEqual(len(self.store.list()), 2)
        self.assertEqual(self.store.get(right["id"])["revision"], 2)
