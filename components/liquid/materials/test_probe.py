import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import probe


class MaterialProbeTests(unittest.TestCase):
    def test_solid_is_available_without_a_display(self):
        with tempfile.TemporaryDirectory() as root:
            data = probe.report({"XDG_CONFIG_HOME": root})
        self.assertEqual(data["requested"], "Auto")
        self.assertEqual(data["selected"], "Solid")
        self.assertTrue(data["profiles"]["Auto"]["available"])
        self.assertTrue(data["profiles"]["Solid"]["available"])
        self.assertFalse(data["profiles"]["Frost"]["available"])
        self.assertFalse(data["profiles"]["Liquid"]["available"])

    def test_labwc_alpha_and_explicit_solid(self):
        with tempfile.TemporaryDirectory() as root:
            env = {"WAYLAND_DISPLAY": "wayland-0", "NEINOS_COMPOSITOR": "labwc",
                   "XDG_CONFIG_HOME": root, "PATH": ""}
            data = probe.report(env)
            self.assertEqual(data["active"], "Translucent")
            self.assertFalse(data["profiles"]["Frost"]["available"])
            config = Path(root) / "neinos-shell"
            config.mkdir()
            (config / "settings.json").write_text('{"appearance":"Solid"}')
            self.assertEqual(probe.report(env)["active"], "Solid")

    def test_an_advertised_protocol_does_not_enable_an_unwired_profile(self):
        registry = (
            "interface: 'org_kde_kwin_blur_manager',          version:  1, name: 18\n"
            "interface: 'ext_background_effect_manager_v1',  version:  1, name: 19\n"
            "interface: 'zwlr_layer_shell_v1',                version:  4, name: 20\n"
        )
        with tempfile.TemporaryDirectory() as root:
            config = Path(root) / "neinos-shell"
            config.mkdir()
            (config / "settings.json").write_text(json.dumps({"appearance": "Liquid"}))
            with patch.object(probe.shutil, "which", return_value="/usr/bin/wayland-info"), patch.object(
                probe.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=registry)
            ):
                data = probe.report({"WAYLAND_DISPLAY": "wayland-0", "XDG_CONFIG_HOME": root})
        self.assertEqual(data["requested"], "Liquid")
        self.assertEqual(data["active"], "Solid")
        self.assertEqual(data["blur_protocols"], ["ext_background_effect_manager_v1", "org_kde_kwin_blur_manager"])
        self.assertFalse(data["profiles"]["Frost"]["available"])
        self.assertIn("no client adapter", data["profiles"]["Frost"]["reason"])

    def test_timed_out_wayland_query_leaves_safe_diagnostics(self):
        with tempfile.TemporaryDirectory() as root, patch.object(
            probe.shutil, "which", return_value="/usr/bin/wayland-info"
        ), patch.object(probe.subprocess, "run", side_effect=subprocess.TimeoutExpired([], 1.5)):
            data = probe.report({"WAYLAND_DISPLAY": "wayland-0", "XDG_CONFIG_HOME": root})
        self.assertEqual(data["blur_protocols"], [])
        self.assertEqual(data["selected"], "Solid")


if __name__ == "__main__":
    unittest.main()
