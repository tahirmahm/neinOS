"""Independent store clients overlap while a real sandbox child waits for input."""

import multiprocessing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import literal_flight
import sandbox
from store import Store


def program(title, value):
    field = "input_" + title
    return {"version": 1, "title": title, "fields": [
        {"id": field, "label": title, "kind": "number", "default": value}],
        "outputs": [{"id": "out", "label": "Result", "op": "multiply", "args": [field, field]}]}


def client(path, title, value, ready, blocked, release, result, objective):
    store = Store(path)
    exchange = sandbox._exchange
    try_lock = literal_flight._try_lock
    pids = []

    def report_child(process, request, deadline):
        pids.append(process.pid)
        ready.set()
        if not release.wait(5):
            raise RuntimeError("test client did not release its worker")
        return exchange(process, request, deadline)

    def report_contention(fd, lock):
        acquired = try_lock(fd, lock)
        if not acquired:
            blocked.set()
        return acquired

    try:
        with patch.object(sandbox, "_exchange", report_child), patch.object(literal_flight, "_try_lock", report_contention):
            if objective:
                record = store.update(objective, {"input_" + title: value}, 1)
            else:
                record = store.create(title, program(title, value))
        result.send((record, pids, None))
    except Exception as error:
        result.send((None, pids, str(error)))
    finally:
        result.close()


class LiteralFlightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "objectives.sqlite3"
        self.store = Store(self.path)
        self.ctx = multiprocessing.get_context("spawn")
        self.signals = []

    def start(self, title, value, *, path=None, objective=None, hold=False):
        ready, blocked, release = [self.ctx.Event() for _ in range(3)]
        self.signals.extend((ready, blocked, release))
        if not hold:
            release.set()
        output, send = self.ctx.Pipe(duplex=False)
        process = self.ctx.Process(target=client, args=(path or self.path, title, value, ready,
                                   blocked, release, send, objective))
        process.start()
        send.close()
        self.addCleanup(output.close)

        def stop():
            if process.is_alive():
                release.set()
            process.join(2)
            if process.is_alive():
                process.terminate()
                process.join(2)
            process.close()

        self.addCleanup(stop)
        return process, ready, blocked, release, output

    def outcome(self, reader):
        self.assertTrue(reader.poll(8), "missing client result")
        record, pids, error = reader.recv()
        self.assertIsNone(error)
        return record, pids

    def test_equivalent_overlapping_independent_clients_share_one_child(self):
        _, ready, _, release, first = self.start("first", 7, hold=True)
        self.assertTrue(ready.wait(5))
        _, _, blocked, _, second = self.start("second", 7)
        self.assertTrue(blocked.wait(5))
        release.set()
        leader, workers = self.outcome(first)
        waiter, others = self.outcome(second)
        self.assertEqual(len(workers), 1)
        self.assertEqual(others, [])
        self.assertNotEqual(leader["id"], waiter["id"])
        self.assertEqual(leader["results"], waiter["results"])
        self.assertEqual(waiter["results"], {"out": 49})
        self.assertNotIn("joined", leader["trace"])
        self.assertEqual(waiter["trace"]["joined"], ["out"])
        self.assertEqual(waiter["trace"]["shared"]["out"]["producer"], leader["id"])
        self.assertEqual(waiter["trace"]["dispatches"], 0)

    def test_distinct_work_and_distinct_databases_can_both_dispatch(self):
        for other_value, other_path in ((9, self.path), (11, self.path.with_name("other.db"))):
            with self.subTest(value=other_value):
                initial = 8 if other_value == 9 else other_value
                _, ready_a, _, release, first = self.start("first", initial, hold=True)
                self.assertTrue(ready_a.wait(5))
                _, ready_b, blocked, _, second = self.start("second", other_value, path=other_path)
                self.assertTrue(ready_b.wait(5))
                self.assertFalse(blocked.is_set())
                release.set()
                record_a, a = self.outcome(first)
                record_b, b = self.outcome(second)
                self.assertEqual(record_a["results"]["out"], initial**2)
                self.assertEqual(record_b["results"]["out"], other_value**2)
                self.assertEqual(len(set(a + b)), 2)

    def test_waiter_recovers_after_owner_process_dies(self):
        owner, ready, _, _, _ = self.start("owner", 12, hold=True)
        self.assertTrue(ready.wait(5))
        _, _, blocked, _, second = self.start("waiting", 12)
        self.assertTrue(blocked.wait(5))
        owner.terminate()
        owner.join(3)
        record, workers = self.outcome(second)
        self.assertEqual(len(workers), 1)
        self.assertNotIn("joined", record["trace"])
        self.assertEqual(record["results"], {"out": 144})
        self.assertEqual([r["id"] for r in self.store.list()], [record["id"]])

    def test_overlapping_edits_have_independent_revision_fences(self):
        a = self.store.create("first", program("first", 2))
        b = self.store.create("second", program("second", 3))
        _, ready, _, release, first = self.start("first", 20, objective=a["id"], hold=True)
        self.assertTrue(ready.wait(5))
        _, _, blocked, _, second = self.start("second", 20, objective=b["id"])
        self.assertTrue(blocked.wait(5))
        self.store.update(b["id"], {"input_second": 4}, 1)
        release.set()
        leader, workers = self.outcome(first)
        self.assertEqual((len(workers), leader["results"]["out"]), (1, 400))
        self.assertTrue(second.poll(6))
        record, other_workers, error = second.recv()
        self.assertIsNone(record)
        self.assertFalse(other_workers)
        self.assertIn("changed", error)
        self.assertEqual(self.store.get(b["id"])["results"], {"out": 16})

    def test_bounded_wait_falls_back_to_an_independent_pure_evaluation(self):
        _, ready, _, release, first = self.start("first", 6, hold=True)
        self.assertTrue(ready.wait(5))
        with patch.object(literal_flight, "WAIT_SECONDS", 0):
            other = self.store.create("second", program("second", 6))
        self.assertEqual(other["trace"]["dispatches"], 1)
        self.assertNotIn("joined", other["trace"])
        release.set()
        leader, workers = self.outcome(first)
        self.assertEqual(len(workers), 1)
        self.assertEqual(leader["results"], other["results"])

    def test_revoked_managed_record_bypasses_literal_flights(self):
        from maintenance import Maintenance
        source = self.store.create("source", program("source", 5))
        target = self.store.create("target", program("target", 2))
        service = Maintenance(self.path)
        service.authorize(target["id"], "input_target", source["id"], "input_source",
                          source_revision=1, target_revision=1)
        service.run_once()
        service.revoke(target["id"])
        _, ready, _, release, first = self.start("literal", 13, hold=True)
        self.assertTrue(ready.wait(5))
        with patch.object(literal_flight.LiteralFlight, "_reserve", side_effect=AssertionError):
            manual = self.store.update(target["id"], {"input_target": 13}, 2)
        release.set()
        leader, _ = self.outcome(first)
        self.assertTrue(manual["managed_sources"])
        self.assertEqual(manual["trace"]["dispatches"], 1)
        self.assertFalse(manual["trace"]["shared"])
        self.assertEqual(leader["results"], manual["results"])
