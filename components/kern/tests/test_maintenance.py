from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock


KERN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KERN))
import maintenance
from maintenance import Maintenance
import sandbox
from store import Store


def graph(title, amount):
    return {"version": 1, "title": title, "fields": [
        {"id": "amount", "label": "Amount", "kind": "number", "default": amount},
        {"id": "factor", "label": "Factor", "kind": "number", "default": 2},
    ], "outputs": [
        {"id": "total", "label": "Total", "op": "multiply", "args": ["amount", "factor"]},
        {"id": "fixed", "label": "Fixed", "op": "add", "args": ["factor", "factor"]},
    ]}


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "objectives.db"
        self.store = Store(self.path)
        self.service = Maintenance(self.path)
        self.source = self.store.create("Observed", graph("Observed", 3))
        self.target = self.store.create("Consumer 1", graph("Consumer", 0))

    def authorize(self, target=None, **options):
        target = target or self.target
        return self.service.authorize(target["id"], "amount", self.source["id"], "total",
                                      target_revision=target["revision"],
                                      source_revision=self.source["revision"], **options)

    def test_shared_activation_selective_repair_and_budget(self):
        other = self.store.create("Consumer 2", graph("Consumer", 0))
        self.authorize(max_runs=2)
        self.authorize(other, max_runs=2)
        for index, value in enumerate((6, 14), 1):
            with mock.patch.object(maintenance.time, "time", return_value=time.time() + 3 * index):
                trace = self.service.run_once()
            self.assertEqual(len(trace), 2)
            self.assertEqual(sum(r["dispatches"] for r in trace), 1)
            self.assertEqual(sum(r["shared"] for r in trace), 1)
            for record in (self.target, other):
                result = self.store.get(record["id"])
                self.assertEqual(result["values"]["amount"], value)
                self.assertEqual(result["results"], {"total": value * 2, "fixed": 4})
                self.assertEqual(result["trace"]["reused"], ["fixed"])
                self.assertEqual(result["provenance"]["maintenance"]["source_revision"], index)
                self.assertTrue(result["managed_sources"])
            if index == 1:
                self.store.update(self.source["id"], {"amount": 7}, self.source["revision"])
        self.assertEqual(self.service.status(other["id"])["state"], "exhausted")
        self.assertEqual(self.service.run_once(), [])

    def test_source_change_after_calculation_rejects_managed_commit(self):
        self.authorize()
        original = sandbox.run

        def mutate_after_calculation(program, values):
            result = original(program, values)
            with mock.patch.object(sandbox, "run", original):
                self.store.update(self.source["id"], {"amount": 4}, self.source["revision"])
            return result

        with mock.patch.object(sandbox, "run", mutate_after_calculation):
            self.assertEqual(self.service.run_once()[0]["outcome"], "stale")
        self.assertEqual(self.store.get(self.target["id"]), self.target)
        self.assertEqual(self.service.status(self.target["id"])["last_source_revision"], 0)
        with mock.patch.object(maintenance.time, "time", return_value=time.time() + 3):
            self.assertEqual(self.service.run_once()[0]["outcome"], "committed")
        self.assertEqual(self.store.get(self.target["id"])["results"]["total"], 16)

    def test_partial_sharing_across_distinct_programs_and_port_names(self):
        first = graph("Forecast", 0)
        first["outputs"].append({"id": "forecast", "label": "Increase", "op": "add",
                                 "args": ["total", "factor"]})
        second = graph("Inventory", 0)
        second["outputs"][0]["id"] = "count"
        second["outputs"].append({"id": "left", "label": "Remaining", "op": "subtract",
                                  "args": ["count", "factor"]})
        a = self.store.create("Forecast increase", first)
        b = self.store.create("Inventory after allocation", second)
        self.authorize(a)
        self.authorize(b)
        trace = self.service.run_once()
        self.assertEqual(sum(r["dispatches"] for r in trace), 2)
        self.assertEqual(sum(r["shared"] for r in trace), 1)
        a, b = self.store.get(a["id"]), self.store.get(b["id"])
        self.assertEqual((a["results"]["forecast"], b["results"]["left"]), (14, 10))
        self.assertEqual(sum(len(r["trace"]["recomputed"]) for r in (a, b)), 3)

    def test_equal_source_bytes_at_new_generation_get_new_validity(self):
        self.authorize()
        self.service.run_once()
        first = self.store.get(self.target["id"])
        # Both source factors change but their selected product stays six.
        self.store.update(self.source["id"], {"amount": 2, "factor": 3}, 1)
        with mock.patch.object(maintenance.time, "time", return_value=time.time() + 3):
            self.service.run_once()
        second = self.store.get(self.target["id"])
        self.assertEqual(first["results"], second["results"])
        self.assertNotEqual(first["provenance"]["nodes"]["total"]["validity_sha256"],
                            second["provenance"]["nodes"]["total"]["validity_sha256"])
        self.assertEqual(first["provenance"]["nodes"]["fixed"], second["provenance"]["nodes"]["fixed"])

    def test_revocation_of_upstream_grant_rejects_derived_publication(self):
        self.authorize()
        self.service.run_once()
        second = self.store.create("Downstream", graph("Consumer", 0))
        self.service.authorize(second["id"], "amount", self.target["id"], "total",
                               target_revision=1, source_revision=2)
        original = sandbox.run

        def withdraw_upstream(program, values):
            result = original(program, values)
            self.service.revoke(self.target["id"])
            return result

        with mock.patch.object(sandbox, "run", withdraw_upstream):
            outcome, = self.service.run_once()
        self.assertEqual(outcome["outcome"], "unauthorized")
        self.assertEqual(self.store.get(second["id"]), second)
        self.assertEqual(self.service.status(second["id"])["state"], "suspended")

    def test_revocation_after_calculation_prevents_publication(self):
        self.authorize()
        original = sandbox.run

        def revoke_after_calculation(program, values):
            result = original(program, values)
            self.service.revoke(self.target["id"])
            return result

        with mock.patch.object(sandbox, "run", revoke_after_calculation):
            self.assertEqual(self.service.run_once()[0]["outcome"], "cancelled")
        state = self.service.status(self.target["id"])
        self.assertEqual((state["state"], state["attempts"][0]["state"]), ("revoked", "revoked"))
        self.assertEqual(self.store.get(self.target["id"]), self.target)
        self.assertEqual(self.service.run_once(), [])

    def test_stale_review_cycle_suspension_and_expiry(self):
        self.authorize()
        with self.assertRaisesRegex(ValueError, "cycle"):
            self.service.authorize(self.source["id"], "amount", self.target["id"], "amount",
                                   target_revision=1, source_revision=1)
        with self.assertRaisesRegex(ValueError, "changed"):
            self.service.authorize(self.target["id"], "amount", self.source["id"], "total",
                                   target_revision=55, source_revision=1)
        self.assertEqual(self.service.suspend(self.target["id"])["state"], "suspended")
        self.assertEqual(self.service.run_once(), [])
        self.authorize(ttl_seconds=1)
        with mock.patch.object(maintenance.time, "time", return_value=time.time() + 3):
            self.assertEqual(self.service.run_once(), [])
            self.assertEqual(self.service.status(self.target["id"])["state"], "expired")

    def test_worker_crash_recovers_and_fences_old_attempt(self):
        self.authorize()
        old = self.service._claim()[0]
        self.assertEqual(self.service.run_once(), [])
        with mock.patch.object(maintenance.time, "time", return_value=time.time() + 65):
            self.assertEqual(Maintenance(self.path).run_once()[0]["outcome"], "committed")
        self.assertEqual(self.service._finish(old, None, "old process", (0, 0)), "cancelled")
        attempts = self.service.status(self.target["id"])["attempts"]
        self.assertEqual([a["state"] for a in attempts], ["committed", "interrupted"])

    def test_multiple_workers_share_admission_budget(self):
        self.authorize()
        for i in range(maintenance.BATCH):
            self.authorize(self.store.create(f"Consumer {i + 2}", graph("Consumer", 0)))
        first = self.service._claim()
        other = Maintenance(self.path)
        self.assertEqual(len(first), maintenance.BATCH)
        self.assertEqual(other._claim(), [])
        self.assertGreater(other._wait_seconds(), 0)
        self.service.revoke(first[0][0]["id"])
        self.assertEqual(len(other._claim()), 1)

    def test_evaluator_change_invalidates_reviewed_program(self):
        self.authorize()
        with mock.patch.object(maintenance.vektor, "EVALUATOR", "test-new-semantics"):
            self.assertEqual(self.service.run_once(), [])
            self.assertEqual(self.service.status(self.target["id"])["state"], "suspended")
            with self.assertRaisesRegex(ValueError, "current evaluator"):
                self.authorize()
        self.assertEqual(self.store.get(self.target["id"]), self.target)

    def test_live_service_after_client_exit_reacts_to_committed_source_changes(self):
        self.authorize(min_interval=1)
        command = ["/usr/bin/python3", "-I", "-B", str(KERN / "maintenance.py"),
                   "--database", str(self.path), "serve"]
        with subprocess.Popen(command, cwd="/", env={}, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as worker:
            try:
                for expected, first in ((12, True), (20, False)):
                    if not first:
                        Store(self.path).update(self.source["id"], {"amount": 5}, 1)
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline:
                        if worker.poll() is not None:
                            self.fail(worker.stderr.read().decode())
                        current = self.store.get(self.target["id"])
                        if current["results"]["total"] == expected:
                            break
                        time.sleep(.025)
                    else:
                        self.fail("separate maintenance service did not publish")
            finally:
                worker.terminate()
                worker.wait(timeout=3)
        self.assertEqual(Maintenance(self.path).status(self.target["id"])["last_source_revision"], 2)


if __name__ == "__main__":
    unittest.main()
