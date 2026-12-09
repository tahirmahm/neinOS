from copy import deepcopy
from datetime import datetime
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import sys

KERN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KERN))
from maintenance import Maintenance
from observation_closure import capture, current
from store import Store


def graph(title, amount):
    return {"version": 1, "title": title,
            "fields": [{"id": "n", "label": "Number", "kind": "number", "default": amount},
                       {"id": "b", "label": "Base", "kind": "number", "default": 2}],
            "outputs": [{"id": "out", "label": "Product", "op": "multiply", "args": ["n", "b"]}]}


class ObservationClosureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "observations.db")
        self.service = Maintenance(self.store.path)
        self.a, self.b, self.c = [self.store.create(title, graph(title, n))
                                  for title, n in (("Root", 5), ("Middle", 3), ("Leaf", 9))]
        self.service.authorize(self.b["id"], "n", self.a["id"], "out",
                               source_revision=1, target_revision=1)
        self.service.run_once()
        self.b = self.store.get(self.b["id"])

    def test_pins_transitive_generations_and_oldest_timestamp(self):
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            pins, oldest = capture(db, self.b, self.c, "n")
            self.assertEqual(pins, {self.a["id"]: 1, self.b["id"]: 2})
            self.assertEqual(oldest, datetime.fromisoformat(self.a["updated_at"]).timestamp())
            self.assertTrue(current(db, pins))
        # An unrelated literal edit still advances this authority's generation.
        self.store.update(self.a["id"], {"n": 2, "b": 5}, 1)
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self.assertFalse(current(db, pins))
            with self.assertRaisesRegex(ValueError, "ancestor changed"):
                capture(db, self.b, self.c, "n")

    def test_retained_target_fields_and_replacement(self):
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            retained, _ = capture(db, self.c, self.b, "b")
            replaced, _ = capture(db, self.c, self.b, "n")
            self.assertEqual(retained, {self.a["id"]: 1, self.c["id"]: 1})
            self.assertEqual(replaced, {self.c["id"]: 1})
            with self.assertRaisesRegex(ValueError, "cyclic"):
                capture(db, self.b, self.a, "n")

    def test_legacy_incomplete_and_out_of_scope_stamps_fail_closed(self):
        with self.store._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            with mock.patch("observation_closure.MAX_OBSERVATIONS", 1):
                with self.assertRaisesRegex(ValueError, "bound"):
                    capture(db, self.b, self.c, "n")
            malformed = deepcopy(self.b)
            del malformed["provenance"]["managed_inputs"]
            with self.assertRaisesRegex(ValueError, "incomplete"):
                capture(db, malformed, self.c, "n")
            malformed = deepcopy(self.b)
            malformed["provenance"]["managed_inputs"]["n"][2] = "unknown"
            with self.assertRaisesRegex(ValueError, "unknown source port"):
                capture(db, malformed, self.c, "n")
            self.assertFalse(current(db, {"unknown": 1}))


if __name__ == "__main__":
    unittest.main()
