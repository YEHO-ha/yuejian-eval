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


if __name__ == "__main__":
    unittest.main()
