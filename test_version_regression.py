"""Version-regression tool tests. python -m unittest test_version_regression"""
import unittest

from tools.version_regression import compare


def row(i, p, g, pol="revision"):
    return {"id": i, "predicted": p, "gold": g, "policy": pol}


class VersionRegressionTest(unittest.TestCase):
    def test_fixed_only_is_not_regression(self):
        base = {"a": row("a", "refutes", "supports"), "b": row("b", "refutes", "refutes")}
        new = {"a": row("a", "supports", "supports"), "b": row("b", "refutes", "refutes")}
        rep = compare(base, new)
        self.assertEqual(rep["transitions"]["fixed"], 1)
        self.assertEqual(rep["transitions"]["regressed"], 0)
        self.assertEqual(rep["new_acc"], 1.0)

    def test_regression_detected(self):
        base = {"a": row("a", "supports", "supports"), "b": row("b", "refutes", "refutes")}
        new = {"a": row("a", "refutes", "supports"), "b": row("b", "refutes", "refutes")}
        rep = compare(base, new)
        self.assertEqual(rep["transitions"]["regressed"], 1)
        self.assertLess(rep["new_acc"], rep["base_acc"])

    def test_per_policy(self):
        base = {"a": row("a", "refutes", "supports", "region")}
        new = {"a": row("a", "supports", "supports", "region")}
        rep = compare(base, new)
        self.assertEqual(rep["per_policy"]["region"]["new_acc"], 1.0)

    def test_coverage_flags_identical_id_sets(self):
        base = {"a": row("a", "supports", "supports"), "b": row("b", "refutes", "refutes")}
        new = {"a": row("a", "supports", "supports"), "b": row("b", "refutes", "refutes")}
        rep = compare(base, new)
        self.assertTrue(rep["coverage"]["ids_identical"])
        self.assertEqual(rep["coverage"]["common_ids"], 2)
        self.assertEqual(rep["coverage"]["base_only"], 0)

    def test_coverage_detects_partial_overlap(self):
        base = {"a": row("a", "supports", "supports"), "b": row("b", "refutes", "refutes")}
        new = {"a": row("a", "supports", "supports"), "c": row("c", "refutes", "refutes")}
        rep = compare(base, new)
        self.assertFalse(rep["coverage"]["ids_identical"])
        self.assertEqual(rep["coverage"]["base_only"], 1)
        self.assertEqual(rep["coverage"]["new_only"], 1)
        self.assertEqual(rep["coverage"]["common_ids"], 1)

    def test_per_policy_reports_delta(self):
        base = {"a": row("a", "refutes", "supports", "region")}
        new = {"a": row("a", "supports", "supports", "region")}
        rep = compare(base, new)
        self.assertAlmostEqual(rep["per_policy"]["region"]["delta"], 1.0, places=6)

if __name__ == "__main__":
    unittest.main()
