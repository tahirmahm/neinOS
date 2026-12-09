import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import virtual_output


class VirtualOutput(unittest.TestCase):
    def setUp(self):
        self.area = tempfile.TemporaryDirectory()
        self.addCleanup(self.area.cleanup)
        env = patch.dict(os.environ, {"XDG_STATE_HOME": self.area.name})
        env.start()
        self.addCleanup(env.stop)
        self.tiny = {"width": 640, "height": 480, "refresh": 74.998, "preferred": True, "current": True}
        self.large = {"width": 1440, "height": 900, "refresh": 59.887}
        self.output = {"name": "Virtual-1", "model": "QEMU Monitor", "enabled": True,
                       "modes": [self.tiny, self.large]}

    def test_only_prefers_advertised_modes(self):
        self.assertEqual(virtual_output.preferred_mode(self.output), self.large)
        self.output["modes"].pop()
        self.assertIsNone(virtual_output.preferred_mode(self.output))

    def test_never_selects_physical_outputs(self):
        for name, model in (("DP-1", "QEMU Monitor"), ("Virtual-1", "Hardware monitor")):
            self.output.update(name=name, model=model)
            self.assertIsNone(virtual_output.preferred_mode(self.output))

    def test_preserves_even_a_manually_selected_tiny_mode(self):
        virtual_output.remember(self.output)
        self.assertEqual(virtual_output.preferred_mode(self.output), self.tiny)

    def test_leaves_nonpreferred_mode_alone(self):
        self.tiny["current"] = False
        self.large["current"] = True
        self.assertIsNone(virtual_output.preferred_mode(self.output))
