from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import thunar_defaults


class ThunarDefaults(unittest.TestCase):
    def test_existing_user_size_is_preserved(self):
        existing = subprocess.CompletedProcess([], 0, stdout="/last-window-height\n/last-view\n")
        with patch.object(thunar_defaults.shutil, "which", return_value="/usr/bin/test"), \
             patch.object(subprocess, "run", return_value=existing) as run:
            thunar_defaults.initialize()
            writes = [call.args[0] for call in run.call_args_list[1:]]
            self.assertEqual({args[args.index("-p") + 1] for args in writes},
                             {"/misc-use-csd", "/last-menubar-visible", "/last-location-bar", "/misc-image-preview-mode"})

    def test_explicit_native_chrome_and_geometry_are_preserved(self):
        keys = "/last-window-maximized\n/misc-use-csd\n/last-menubar-visible\n/last-location-bar\n/misc-image-preview-mode\n"
        existing = subprocess.CompletedProcess([], 0, stdout=keys)
        with patch.object(thunar_defaults.shutil, "which", return_value="/usr/bin/test"), \
             patch.object(subprocess, "run", return_value=existing) as run:
            thunar_defaults.initialize()
            self.assertEqual(run.call_count, 1)

    def test_first_native_window_is_sized_in_logical_pixels(self):
        output = {"enabled": True, "scale": 1.5, "transform": "normal",
                  "modes": [{"width": 2160, "height": 1350, "current": True}]}
        self.assertEqual(thunar_defaults.initial_size([output]), (878, 549))
        output["transform"] = "90"
        self.assertEqual(thunar_defaults.initial_size([output]), (549, 878))
        self.assertIsNone(thunar_defaults.initial_size([{"enabled": False}]))
