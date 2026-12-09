import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import services


class ServiceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root / "config"),
                         XDG_RUNTIME_DIR=str(self.root / "runtime"))
        env.start()
        self.addCleanup(env.stop)
        self.store = services.Preferences()

    def test_cold_material_query_retries_only_a_timeout(self):
        expired = services.subprocess.TimeoutExpired(["neinos-materials"], 4)
        delayed = services.ServiceError("material status timed out")
        delayed.__cause__ = expired
        state = services.fallback_materials()
        state.update(selected="Frost", active="Frost")
        with patch.object(services, "command", side_effect=[delayed, json.dumps(state)]) as run:
            self.assertEqual(services.materials()["active"], "Frost")
            self.assertEqual(run.call_args.kwargs, {"timeout": 15})
        with patch.object(services, "command", side_effect=[delayed, delayed]) as run:
            self.assertEqual(services.materials()["selected"], "Solid")
            self.assertEqual(run.call_count, 2)
        with patch.object(services, "command", side_effect=services.ServiceError("unavailable")) as run:
            self.assertEqual(services.materials()["selected"], "Solid")
            self.assertEqual(run.call_count, 1)

    def test_control_modules_recover_order_from_old_or_malformed_preferences(self):
        expected = list(services.CONTROL_MODULES)
        self.assertEqual(services.control_layout({"controlCentre": None})["order"], expected)
        prefs = {"controlCentre": {"order": ["sound", "sound", 9, "future"], "hidden": ["brightness", "future"],
                                   "wide": True, "pinned": "no"}}
        layout = services.control_layout(prefs)
        self.assertEqual(layout["order"], ["sound", "connections", "brightness", "actions"])
        self.assertEqual(layout["hidden"], ["brightness"])
        self.assertTrue(layout["wide"])
        self.assertFalse(layout["pinned"])

    def test_backlight_reads_real_scale_and_handles_virtual_display(self):
        self.assertEqual(services.backlight(self.root), {"available": False})
        device = self.root / "panel0"
        device.mkdir()
        (device / "brightness").write_text("26")
        (device / "max_brightness").write_text("52")
        with patch("services.shutil.which", return_value="/usr/bin/busctl"):
            self.assertEqual(services.backlight(self.root),
                             {"available": True, "device": "panel0", "max": 52, "value": 50})

    def test_preferences_preserve_other_components_and_private_permissions(self):
        self.store.update(lambda data: data.update(dock={"order": ["files"]}, outputs={"DP-1": "1.25"}))
        self.store.update(lambda data: data.update(scheme="dark", reducedMotion=True))
        current = self.store.read()
        self.assertEqual(current["dock"], {"order": ["files"]})
        self.assertEqual(current["outputs"], {"DP-1": "1.25"})
        self.assertEqual(current["scheme"], "dark")
        self.assertEqual(self.store.path.stat().st_mode & 0o777, 0o600)

    def test_corrupt_existing_preferences_are_not_overwritten(self):
        self.store.directory.mkdir(parents=True)
        self.store.path.write_text("{")
        with self.assertRaises(services.ServiceError):
            self.store.update(lambda data: data.update(scheme="dark"))
        self.assertEqual(self.store.path.read_text(), "{")

    def test_display_filters_unsafe_scales_using_rotation(self):
        data = [{"enabled": True, "name": "DP-1", "description": "Display", "scale": 1,
                 "modes": [{"current": True, "width": 1080, "height": 1920}], "transform": "90"},
                {"enabled": False, "name": "DP-2"}]
        with patch.object(services, "command", return_value=json.dumps(data)):
            (display,) = services.display_outputs()
        self.assertEqual(display["name"], "DP-1")
        self.assertEqual([row["value"] for row in display["options"]], [1, 1.25, 1.5, 1.75, 2])

    def test_virtual_display_label_preserves_wayland_identity(self):
        outputs = [{"enabled": True, "name": "Virtual-1", "description": "Red Hat, Inc. QEMU Monitor",
                    "scale": 1.25, "modes": [{"current": True, "width": 1280, "height": 800}]}]
        with patch.object(services, "command", return_value=json.dumps(outputs)):
            (display,) = services.display_outputs()
        self.assertEqual((display["name"], display["label"], display["scale"]), ("Virtual-1", "Virtual display", 1.25))

    def preview(self):
        self.preview_service = services.DisplayPreview(self.store)
        output = {"name": "DP-1", "scale": 1.0, "options": [{"value": 1.25}]}
        devices = patch.object(services, "display_outputs", return_value=[output])
        self.devices = devices.start()
        self.addCleanup(devices.stop)
        scale = patch.object(services, "set_scale")
        self.scale = scale.start()
        self.addCleanup(scale.stop)
        subprocess = patch.object(services.subprocess, "Popen")
        self.launch = subprocess.start()
        self.addCleanup(subprocess.stop)
        return output

    def test_scale_is_persisted_only_with_valid_live_approval(self):
        self.preview()
        state = self.preview_service.start("DP-1", 1.25, ["watchdog"])
        self.scale.assert_called_once_with("DP-1", 1.25)
        self.assertEqual(self.store.read(), {})
        self.assertFalse(self.preview_service.finish("other-token", True))
        self.assertTrue(self.preview_service.finish(state["token"], True))
        self.assertEqual(self.store.read()["outputs"], {"DP-1": "1.25"})
        self.assertFalse(self.preview_service.finish(state["token"], True))

    def test_expired_preview_restores_without_writing_preferences(self):
        output = self.preview()
        with patch.object(services.time, "monotonic", return_value=100):
            state = self.preview_service.start("DP-1", 1.25, ["watchdog"])
        output["scale"] = 1.25
        with patch.object(services.time, "monotonic", return_value=120):
            self.assertFalse(self.preview_service.finish(state["token"], True))
        self.assertEqual(self.scale.call_args.args, ("DP-1", 1.0))
        self.assertEqual(self.store.read(), {})

    def test_failed_watchdog_spawn_cannot_apply_or_block_the_next_request(self):
        self.preview()
        self.launch.side_effect = OSError("spawn failed")
        with self.assertRaises(services.ServiceError):
            self.preview_service.start("DP-1", 1.25, ["watchdog"])
        self.scale.assert_not_called()
        self.launch.side_effect = None
        self.assertIn("token", self.preview_service.start("DP-1", 1.25, ["watchdog"]))

    def test_display_retry_distinguishes_query_failure_from_disconnect(self):
        with patch.object(services.time, "sleep"), patch.object(services, "command",
                side_effect=[services.ServiceError("timed out"), "[]"]):
            self.assertEqual(services.display_outputs(), [])
        with patch.object(services.time, "sleep"), patch.object(services, "command",
                side_effect=services.ServiceError("timed out")):
            with self.assertRaisesRegex(services.ServiceError, "did not return"):
                services.display_outputs()

    def test_restore_keeps_receipt_until_compositor_can_confirm(self):
        output = self.preview()
        state = self.preview_service.start("DP-1", 1.25, ["watchdog"])
        self.devices.side_effect = services.ServiceError("display query failed")
        with self.assertRaises(services.ServiceError):
            self.preview_service.finish(state["token"], False)
        _, receipt = self.preview_service._paths()
        self.assertTrue(receipt.exists())
        self.devices.side_effect = None
        output["scale"] = 1.25
        self.preview_service.finish(state["token"], False)
        self.scale.assert_called_with("DP-1", 1.0)
        self.assertFalse(receipt.exists())

    def test_sink_listing_distinguishes_current_and_excludes_dummy(self):
        status = """Audio
 ├─ Sinks:
 │  *   46. Built-in Audio [vol: 0.61]
 │      54. Speakers [vol: 0.80]
 │      55. Dummy Output [vol: 1.00]
 ├─ Sources:
 │      60. Microphone [vol: 1.00]
"""
        self.assertEqual(services.parse_sinks(status), [
            {"id": "46", "name": "Built-in Audio", "active": True},
            {"id": "54", "name": "Speakers", "active": False},
        ])

    def test_network_reports_local_connection_and_wifi_capabilities(self):
        with patch.object(services, "command", side_effect=["connected (local only):limited:enabled\n",
                 "ethernet:connected:Office\\:Lab\nwifi:unavailable:\n"]):
            state = services.network()
        self.assertEqual(state["stateLabel"], "Connected locally")
        self.assertEqual(state["name"], "Office:Lab")
        self.assertTrue(state["wifiAvailable"])
        self.assertEqual(state["wifiName"], "")

    def test_material_capability_fallback_disables_fake_effects(self):
        with patch.object(services, "command", side_effect=services.ServiceError("unavailable")):
            state = services.materials()
        self.assertEqual(state["selected"], "Solid")
        self.assertTrue(state["profiles"]["Solid"]["available"])
        self.assertFalse(state["profiles"]["Liquid"]["available"])
        self.assertFalse(state["profiles"]["Frost"]["available"])


if __name__ == "__main__":
    unittest.main()
