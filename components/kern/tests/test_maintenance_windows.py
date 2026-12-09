from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

import maintenance
from maintenance import Maintenance
import store as store_module
from store import Store


def program(value):
    return {"version": 1, "title": "Timing probe",
            "fields": [{"id": "sample", "label": "Sample", "kind": "number", "default": value}],
            "outputs": [{"id": "total", "label": "Total", "op": "add", "args": ["sample", "sample"]}]}


class WindowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "policy.db"
        self.store = Store(self.path)
        self.source = self.store.create("Source", program(7))
        self.target = self.store.create("Target", program(0))
        self.service = Maintenance(self.path)

    def grant(self, consumer=None, **options):
        consumer = consumer or self.target
        return self.service.authorize(consumer["id"], "sample", self.source["id"], "total",
                                      target_revision=consumer["revision"], source_revision=self.source["revision"],
                                      **options)

    def test_prepolicy_database_migrates_without_changing_review_or_attempt_bounds(self):
        path = self.path.with_name("old.sqlite3")
        store = Store(path)
        source = store.create("Source", program(11))
        target = store.create("Target", program(1))
        with store._connect() as db:
            db.executescript(maintenance._SCHEMA)
            db.execute("INSERT INTO maintenance VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (target["id"], "sample", source["id"], "total", maintenance._program_version(source),
                        maintenance._program_version(target), "pinned-grant", "waiting", 4,
                        time.time() + 7200, 3, 0, 0, "", None, 0))
        migrated = Maintenance(path)
        info = migrated.status(target["id"])
        self.assertEqual((info["grant_id"], info["priority"], info["deadline_seconds"], info["max_age_seconds"]),
                         ("pinned-grant", 0, None, None))
        self.assertEqual(migrated.run_once()[0]["outcome"], "committed")
        self.assertEqual(migrated.status(target["id"])["remaining"], 3)
        self.assertEqual(store.get(target["id"])["results"]["total"], 44)

    def test_invalid_window_or_priority_does_not_replace_valid_grant(self):
        old = self.grant(priority=1, deadline_seconds=20)
        for kwargs in ({"max_age_seconds": 0}, {"deadline_seconds": 0}, {"priority": True},
                       {"deadline_seconds": 2678401}, {"priority": 2}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.grant(**kwargs)
        self.assertEqual(self.service.status(self.target["id"])["grant_id"], old["grant_id"])

    def test_freshness_remains_anchored_through_renewal_and_new_process(self):
        source_time = datetime.fromisoformat(self.source["updated_at"]).timestamp()
        with patch.object(maintenance.time, "time", return_value=source_time + 9):
            original = self.grant(max_age_seconds=2, deadline_seconds=15)
            self.assertEqual(self.service.run_once()[0]["outcome"], "too_old")
            replacement = self.grant(max_age_seconds=2, deadline_seconds=15)
            self.assertNotEqual(original["grant_id"], replacement["grant_id"])
            self.assertEqual(self.service.run_once()[0]["outcome"], "too_old")
        info = self.service.status(self.target["id"])
        self.assertEqual(info["skipped_revision"], 1)
        self.assertEqual(info["last_source_revision"], 0)
        self.assertEqual(info["remaining"], 15)
        self.assertEqual([a["dispatches"] for a in info["attempts"]], [0, 0])
        self.assertAlmostEqual(info["attempts"][0]["fresh_until"], source_time + 2, places=4)
        self.assertAlmostEqual(info["attempts"][0]["deadline_at"], replacement["issued_at"] + 15, places=4)
        command = ["/usr/bin/python3", "-I", str(Path(maintenance.__file__)), "--database", str(self.path), "run-once"]
        self.assertEqual(json.loads(subprocess.check_output(command, timeout=8)), [])
        self.assertEqual(self.store.get(self.target["id"]), self.target)

    def test_late_publication_rolls_back_registry_and_waits_for_next_generation(self):
        now = time.time() + .2
        old_publish = self.store._publish
        wall = [now]
        def cross_window(db, record, revision):
            old_publish(db, record, revision)
            wall[0] += 5
        with patch.object(maintenance.time, "time", side_effect=lambda: wall[0]):
            self.grant(deadline_seconds=2)
            with patch.object(self.service.store, "_publish", cross_window):
                self.assertEqual(self.service.run_once()[0]["outcome"], "late")
            info = self.service.status(self.target["id"])
            self.assertEqual(info["skipped_revision"], 1)
            self.assertEqual(info["last_source_revision"], 0)
            self.assertEqual(self.service.run_once(), [])
            self.assertEqual(self.store.get(self.target["id"]), self.target)
            with self.store._connect() as db:
                state = db.execute("SELECT inputs FROM capability_state WHERE owner=? AND version=1",
                                   (self.target["id"],)).fetchone()[0]
                self.assertEqual(json.loads(state)["values"], self.target["values"])
        stamp = datetime.fromtimestamp(wall[0], timezone.utc).isoformat()
        with patch.object(store_module, "_timestamp", return_value=stamp):
            self.source = self.store.update(self.source["id"], {"sample": 13}, 1)
        with patch.object(maintenance.time, "time", return_value=wall[0]+.1):
            self.assertEqual(Maintenance(self.path).run_once()[0]["outcome"], "committed")
        self.assertEqual(self.store.get(self.target["id"])["results"]["total"], 52)

    def test_renewal_revocation_and_source_revision_fence_inflight_jobs(self):
        self.grant(deadline_seconds=20)
        job = self.service._claim()[0]
        renewed = self.grant(deadline_seconds=12)
        self.assertEqual(self.service._finish(job, None, "", (0, 0)), "cancelled")
        self.assertEqual(renewed["attempts"][0]["state"], "replaced")
        job = self.service._claim()[0]
        self.service.revoke(self.target["id"])
        self.assertEqual(self.service._finish(job, None, "", (0, 0)), "cancelled")
        self.grant(max_age_seconds=45)
        job = self.service._claim()[0]
        self.source = self.store.update(self.source["id"], {"sample": 9}, 1)
        self.assertEqual(self.service._finish(job, None, "skip", (0, 0)), "stale")
        self.assertEqual(self.store.get(self.target["id"]), self.target)

    def test_aged_candidate_served_despite_new_short_deadlines_after_restart(self):
        self.grant()
        with patch.object(maintenance, "BATCH", 1):
            for i in range(maintenance.MAX_BYPASSES):
                urgent = self.store.create(f"New {i}", program(0))
                self.grant(urgent, deadline_seconds=20)
                self.assertEqual(self.service.run_once()[0]["target_id"], urgent["id"])
            self.assertEqual(self.service.status(self.target["id"])["bypasses"], maintenance.MAX_BYPASSES)
            new = self.store.create("New urgent demand", program(0))
            self.grant(new, deadline_seconds=10)
            other = Maintenance(self.path)
            self.assertEqual(other.run_once()[0]["target_id"], self.target["id"])
            self.assertEqual(other.status(self.target["id"])["bypasses"], 0)

    def test_intermediate_snapshot_cannot_publish_after_ancestor_changes(self):
        self.grant(min_interval=1)
        self.service.run_once()
        upstream = self.store.get(self.target["id"])
        consumer = self.store.create("Consumer", program(0))
        self.service.authorize(consumer["id"], "sample", upstream["id"], "total",
                               target_revision=1, source_revision=upstream["revision"])
        job = self.service._claim()[0]
        self.assertIn(self.source["id"], job.observations)
        self.source = self.store.update(self.source["id"], {"sample": 12}, 1)
        self.assertEqual(self.service._finish(job, None, "", (0, 0)), "stale_lineage")
        self.assertEqual(self.store.get(consumer["id"]), consumer)
        self.assertGreater(self.service._wait_seconds(), 0)
        with patch.object(maintenance.time, "time", return_value=time.time()+3):
            first = self.service.run_once()
            self.assertEqual([x["target_id"] for x in first], [self.target["id"]])
            second = self.service.run_once()
            self.assertEqual([x["outcome"] for x in second], ["committed"])
        self.assertEqual(self.store.get(consumer["id"])["results"]["total"], 96)

    def test_authority_expiring_during_staged_publish_rolls_back(self):
        wall = [time.time()+30]
        with patch.object(maintenance.time, "time", side_effect=lambda: wall[0]):
            self.grant(ttl_seconds=3)
            self.service.run_once()
            parent = self.store.get(self.target["id"])
            consumer = self.store.create("Child", program(0))
            self.service.authorize(consumer["id"], "sample", parent["id"], "total", target_revision=1,
                                   source_revision=parent["revision"], ttl_seconds=90, deadline_seconds=60)
            publish = self.service.store._publish
            def expire_predecessor(db, updated, revision):
                publish(db, updated, revision)
                wall[0] += 5
            with patch.object(self.service.store, "_publish", expire_predecessor):
                self.assertEqual(self.service.run_once()[0]["outcome"], "unauthorized")
            self.assertEqual(self.store.get(consumer["id"]), consumer)
            self.assertEqual(self.service.status(consumer["id"])["state"], "suspended")

    def test_age_horizon_covers_fresh_derived_result_with_old_ancestor(self):
        old = datetime.fromisoformat(self.source["updated_at"]).timestamp()
        new = datetime.fromtimestamp(old+20, timezone.utc).isoformat()
        with patch.object(store_module, "_timestamp", return_value=new), \
                patch.object(maintenance.time, "time", return_value=old+20):
            self.grant()
            self.service.run_once()
            intermediate = self.store.get(self.target["id"])
            consumer = self.store.create("Young snapshot", program(0))
            self.service.authorize(consumer["id"], "sample", intermediate["id"], "total",
                                   target_revision=1, source_revision=intermediate["revision"], max_age_seconds=5)
            result = self.service.run_once()[0]
            self.assertEqual((result["outcome"], result["dispatches"]), ("too_old", 0))
            attempt = self.service.status(consumer["id"])["attempts"][0]
            self.assertAlmostEqual(attempt["fresh_until"], old+5, places=4)

    def test_reboot_fences_claim_even_when_old_wall_lease_has_time_left(self):
        self.grant(min_interval=1, deadline_seconds=25)
        old = self.service._claim()[0]
        new_process = Maintenance(self.path)
        new_process.boot = "different-os-boot"
        with patch.object(maintenance.time, "time", return_value=time.time()+2):
            self.assertEqual(new_process.run_once()[0]["outcome"], "committed")
        self.assertEqual(self.service._finish(old, None, "", (0, 0)), "cancelled")
        self.assertEqual([r["state"] for r in new_process.status(self.target["id"])["attempts"]],
                         ["committed", "interrupted"])

    def test_clock_rollback_defers_future_release_and_cannot_extend_active_horizon(self):
        wall, boot = [time.time()+1], [1000.0]
        with patch.object(maintenance.time, "time", side_effect=lambda: wall[0]), \
                patch.object(maintenance, "_boottime", side_effect=lambda: boot[0]):
            grant = self.grant(deadline_seconds=4)
            wall[0] -= 2
            self.assertEqual(self.service.run_once(), [])
            self.assertEqual(self.service.status(self.target["id"])["remaining"], 16)
            wall[0] = grant["issued_at"]
            job = self.service._claim()[0]
            wall[0] -= 3
            boot[0] += 4
            self.assertEqual(self.service._finish(job, None, "", (0, 0)), "late")
            self.assertEqual(self.store.get(self.target["id"]), self.target)


if __name__ == "__main__":
    unittest.main()
