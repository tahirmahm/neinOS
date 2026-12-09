import unittest
from unittest.mock import patch

import wayfire_profile as wp

MATCHER = " | ".join(f'app_id is "{name}"' for name in sorted(wp.SCOPE))
META = {"schema": 1, "debian_wayfire": "0.9.0-5"}
BOTH = {str(wp.PLUGIN), str(wp.PRIVATE)}


class WayfireMaterials(unittest.TestCase):
    @patch.object(wp, "verified_file", return_value=True)
    def test_only_live_mapped_calibrated_private_base_enables_refraction(self, verify):
        for switch, mapped, active in [
            ("true", BOTH, "Liquid"), ("false", BOTH, "Frost"),
            ("true", {str(wp.PLUGIN), str(wp.STOCK)}, "Frost"),
            ("true", {str(wp.PRIVATE)}, None), ("true", set(), None),
        ]:
            with self.subTest(switch=switch, mapped=mapped):
                self.assertEqual(wp.classify(META, "ipc blur", MATCHER, "kawase", switch, mapped)["active"], active)
        self.assertIsNone(wp.classify(META, "ipc", MATCHER, "kawase", "true", BOTH)["active"])

    @patch.object(wp, "verified_file", return_value=True)
    def test_scope_and_method_must_match_calibration(self, verify):
        for matcher, method in [(MATCHER + " | type is \"toplevel\"", "kawase"),
                                ('app_id is "neinos-panel"', "kawase"), (MATCHER, "gaussian")]:
            self.assertFalse(wp.classify(META, "blur", matcher, method, "true", BOTH))

    @patch.object(wp, "verified_file", return_value=False)
    def test_unverified_plugin_never_enables_profiles(self, verify):
        self.assertFalse(wp.classify(META, "blur", MATCHER, "kawase", "true", BOTH))
