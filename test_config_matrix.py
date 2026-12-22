"""config_matrix: run every service configuration, and refuse to let different item sets look ranked."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import config_matrix as cm  # noqa: E402

CFG = os.path.join(HERE, "examples", "service_configs_v9_matrix.json")


class BuildTest(unittest.TestCase):
    def test_three_configs_run_and_report_their_own_denominator(self):
        if not os.path.exists(CFG):
            self.skipTest("config missing")
        res = cm.build(CFG)
        rows = {r["scenario"]: r for r in res["rows"]}
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows["A_tristate_zh_g25"]["n"], 600)
        self.assertEqual(rows["C_canto_legal_g18"]["n"], 360)
        self.assertAlmostEqual(rows["A_tristate_zh_g25"]["coverage"], 0.35, places=3)
        self.assertAlmostEqual(rows["C_canto_legal_g18"]["coverage"], 0.4944, places=3)

    def test_same_item_set_is_declared_comparable_and_others_are_not(self):
        if not os.path.exists(CFG):
            self.skipTest("config missing")
        res = cm.build(CFG)
        rows = {r["scenario"]: r for r in res["rows"]}
        self.assertIn("B_binary_zh_proj", rows["A_tristate_zh_g25"]["comparable_with"])
        self.assertEqual(rows["C_canto_legal_g18"]["comparable_with"], [])
        self.assertIn("不得与其它行比较", rows["C_canto_legal_g18"]["comparison_rule"])

    def test_cross_item_set_differences_are_flagged_as_meaningless(self):
        if not os.path.exists(CFG):
            self.skipTest("config missing")
        res = cm.build(CFG)
        warns = res["summary"]["warnings"]
        self.assertEqual(len(warns), 2)          # the two A/B vs C pairs
        self.assertTrue(all("无意义" in w for w in warns))

    def test_binary_projection_trades_accuracy_for_coverage_not_a_free_gain(self):
        if not os.path.exists(CFG):
            self.skipTest("config missing")
        rows = {r["scenario"]: r for r in cm.build(CFG)["rows"]}
        a, b = rows["A_tristate_zh_g25"], rows["B_binary_zh_proj"]
        self.assertGreater(b["coverage"], a["coverage"])        # covers more items
        self.assertLess(b["auto_acc"], a["auto_acc"])           # at lower accuracy
        self.assertLessEqual(b["model_acc"], 1.0)

    def test_html_is_offline_and_states_the_rule(self):
        if not os.path.exists(CFG):
            self.skipTest("config missing")
        with tempfile.TemporaryDirectory() as td:
            out = cm.run(CFG, td)
            html = open(out["html"], encoding="utf-8").read()
            self.assertNotIn("http://", html)
            self.assertNotIn("https://", html)
            self.assertNotIn("<script", html)
            self.assertIn("不可比较警告", html)
            self.assertTrue(os.path.exists(out["json"]))


if __name__ == "__main__":
    unittest.main()
