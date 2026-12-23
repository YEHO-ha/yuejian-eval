"""power: exact paired-comparison sample size. The 600-pair rule should be a consequence, not a slogan."""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import power as pw  # noqa: E402


class PowerTest(unittest.TestCase):
    def test_power_rises_with_n_and_with_effect(self):
        self.assertLess(pw.power(200, 0.10, 0.04), pw.power(600, 0.10, 0.04))
        self.assertLess(pw.power(600, 0.10, 0.03), pw.power(600, 0.10, 0.06))

    def test_no_effect_gives_alpha(self):
        self.assertAlmostEqual(pw.power(600, 0.10, 0.0), pw.ALPHA, places=6)

    def test_smallest_n_is_a_threshold(self):
        n = pw.smallest_n(0.10, 0.03)
        self.assertGreaterEqual(pw.power(n, 0.10, 0.03), 0.80)
        self.assertLess(pw.power(n - 1, 0.10, 0.03), 0.80)

    def test_smaller_effect_needs_more_items(self):
        self.assertLess(pw.smallest_n(0.10, 0.05), pw.smallest_n(0.10, 0.03))
        self.assertLess(pw.smallest_n(0.05, 0.03), pw.smallest_n(0.20, 0.03))

    def test_600_pairs_detect_about_four_points_at_ten_percent_discordance(self):
        m = pw.mde(600, 0.10)
        self.assertGreater(m, 0.030)
        self.assertLess(m, 0.050)
        self.assertGreater(pw.power(600, 0.10, m), 0.79)

    def test_known_requirements(self):
        self.assertEqual(pw.smallest_n(0.10, 0.03), 915)
        self.assertEqual(pw.smallest_n(0.10, 0.05), 295)

    def test_mde_zero_discordance_is_zero_not_crash(self):
        # no discordant pairs -> nothing to detect, MDE 0.0 (guards divide-by-zero in power())
        self.assertEqual(pw.mde(123, 0.0), 0.0)

    def test_se_matches_worst_case_formula(self):
        self.assertAlmostEqual(pw.se_pp(600), 2.887, places=3)
        self.assertAlmostEqual(pw.se_pp(100), 7.071, places=3)

    def test_cli_emits_json(self):
        out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "power.py"),
                              "--n", "600", "--pi-d", "0.10", "--delta", "0.03"],
                             capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        d = json.loads(out.stdout)
        self.assertEqual(d["n_required"]["n"], 915)
        self.assertEqual(d["mde_at_n"]["n"], 600)


if __name__ == "__main__":
    unittest.main()
