"""Real Objective maintenance, bounded Mission Control history and native inspection navigation."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from native_workspace import click, find, load, QGuiApplication, QTest, Qt, store, wait
from maintenance import Maintenance
from mission import MissionSource, pressure


def program(title, amount):
    return {"version": 1, "title": title, "fields": [
        {"id": "amount", "label": "Incoming units", "kind": "number", "default": amount},
        {"id": "factor", "label": "Multiplier", "kind": "number", "default": 2}],
        "outputs": [{"id": "units", "label": "Units due", "op": "multiply", "args": ["amount", "factor"]}]}


class MissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])

    def test_native_mission(self):
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"XDG_DATA_HOME": state}):
            source = MissionSource()
            initial = source.snapshot()
            self.assertEqual((initial["objectives"], initial["grant_count"], initial["attempts"]), (0, 0, []))
            db = store()
            watched = db.create("Observe incoming batches", program("Incoming deliveries", 10))
            targets = [db.create("Track upcoming units", program(title, 0)) for title in ("March forecast", "Assembly line")]
            service = Maintenance()
            for target in targets:
                service.authorize(target["id"], "amount", watched["id"], "units",
                                  target_revision=1, source_revision=1)
            service.run_once()
            service.revoke(targets[0]["id"])
            actual = source.snapshot()
            self.assertEqual((actual["objectives"], actual["grant_count"]), (3, 2))
            self.assertEqual(actual["counts"], {"revoked": 1, "waiting": 1})
            self.assertEqual(len(actual["attempts"]), 2)
            self.assertEqual((actual["dispatches"], actual["shared"], actual["rejected"]), (1, 1, 0))

            engine, bridge = load(self.app, "objects")
            window = engine.rootObjects()[0]
            root = window.contentItem()
            wait(self.app, lambda: not bridge.working and find(root, "missionRoute") and window.isExposed(), "Objectives")
            click(window, find(root, "missionRoute"))
            wait(self.app, lambda: bridge.mission.snapshot.get("grant_count") == 2, "Mission Control")
            self.assertEqual(bridge.page, "mission")
            click(window, find(root, "missionTab1"))
            self.assertEqual(bridge.mission.snapshot["attempts"][0]["state"], "committed")
            click(window, find(root, "missionTab2"))
            click(window, find(root, "missionTab0"))
            # Allow the scene graph to position newly instantiated delegate rows.
            QTest.qWait(80)
            click(window, find(root, "missionGrant_" + targets[1]["id"]))
            wait(self.app, lambda: bridge.page == "workspace" and bridge.maintenance.get("state") == "waiting", "grant inspection")
            self.assertEqual(bridge.record["id"], targets[1]["id"])
            bridge.maintain("revoke", {})
            wait(self.app, lambda: bridge.maintenance.get("state") == "revoked", "revoke")
            QTest.keyClick(window, Qt.Key_Escape)
            wait(self.app, lambda: bridge.page == "mission" and bridge.mission.snapshot["counts"].get("revoked") == 2, "updated Mission Control")
            QTest.keyClick(window, Qt.Key_Escape)
            wait(self.app, lambda: bridge.page == "objects" and not bridge.working, "back to Objectives")
            window.close()

    def test_native_authorization_passes_selected_time_windows(self):
        with tempfile.TemporaryDirectory() as state, patch.dict(os.environ, {"XDG_DATA_HOME": state}):
            db = store()
            watched = db.create("Observe incoming", program("Incoming", 4))
            target = db.create("Estimate", program("Consumer", 0))
            engine, bridge = load(self.app, "objects")
            window = engine.rootObjects()[0]
            root = window.contentItem()
            wait(self.app, lambda: not bridge.working and window.isExposed(), "Objectives")
            bridge.open(target["id"])
            wait(self.app, lambda: bridge.page == "workspace" and not bridge.working, "Workspace")
            click(window, find(root, "inspectButton"))
            click(window, find(root, "maintenanceToggle"))
            wait(self.app, lambda: not bridge.working and find(root, "chooseMaintenanceSource"), "Grant controls")
            bridge.listSources()
            wait(self.app, lambda: not bridge.working and find(root, "maintenanceSource").property("count") == 1,
                 "Source chooser")
            bridge.loadSources([watched["id"]])
            wait(self.app, lambda: not bridge.working and find(root, "maintenanceTiming").isVisible(), "Review source")
            timing = find(root, "maintenanceTiming")
            timing.forceActiveFocus()
            QTest.keyClick(window, Qt.Key_Space)
            deadline = find(root, "maintenanceDeadline")
            age = find(root, "maintenanceFreshness")
            self.assertTrue(deadline.isVisible() and age.isVisible())
            deadline.setProperty("currentIndex", 2)
            age.setProperty("currentIndex", 1)
            authorize = find(root, "authorizeMaintenance")
            authorize.forceActiveFocus()
            QTest.keyClick(window, Qt.Key_Space)
            wait(self.app, lambda: bridge.maintenance.get("state") == "waiting", "Reviewed time limits")
            grant, = MissionSource().snapshot()["grants"]
            self.assertEqual((grant["id"], grant["deadline_seconds"], grant["max_age_seconds"]),
                             (target["id"], 60, 30))
            window.close()

    def test_pressure_requires_observed_readings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertEqual(pressure(root), {})
            (root / "memory").write_text("some avg10=2.13 avg60=4.2 avg300=0.07 total=2990\n")
            (root / "io").write_text("some avg10=nan avg60=0.0 avg300=0.0 total=0\n")
            self.assertEqual(pressure(root), {"memory": 2.13})


if __name__ == "__main__":
    unittest.main()
