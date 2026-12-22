import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import audit_plan as ap  # noqa: E402


class AuditPlanTest(unittest.TestCase):
    def test_detection_sample_size(self):
        # 8.19% error rate, 95% detection -> ~36 samples
        self.assertEqual(ap.sample_for_detection(0.0819, 0.95), 36)

    def test_zero_error_rate(self):
        self.assertIsNone(ap.sample_for_detection(0.0))

    def test_upper_bound_rule_of_three(self):
        self.assertAlmostEqual(ap.upper_bound_zero_errors(300, 0.95), 1 - 0.05 ** (1 / 300), places=6)
        self.assertLess(ap.upper_bound_zero_errors(300, 0.95), 0.011)

    def test_plan_fields(self):
        rep = ap.plan(989, 0.0819, 0.95, audited=36)
        self.assertEqual(rep["auto_n"], 989)
        self.assertEqual(rep["audit_n_for_detection"], 36)
        self.assertIn("upper95_if_zero_errors", rep)
        self.assertAlmostEqual(rep["expected_errors"], 81.0, places=1)


if __name__ == "__main__":
    unittest.main()
