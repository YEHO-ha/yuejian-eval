import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402


def row(i, p, gold):
    return {"id": i, "order": ("supports", "refutes", "insufficient"), "probs": p, "gold": gold}


class FrontierTest(unittest.TestCase):
    def test_targets_reachable(self):
        rows = [row("a", [0.90, 0.05, 0.05], "supports"),
                row("b", [0.05, 0.90, 0.05], "refutes"),
                row("c", [0.05, 0.05, 0.90], "insufficient"),
                row("d", [0.99, 0.005, 0.005], "refutes")]  # confident but wrong -> caps best accuracy at 75%
        f = sp.frontier(rows, targets=(0.5, 0.9))
        self.assertEqual(f["n"], 4)
        self.assertAlmostEqual(f["targets"]["0.5"]["coverage"], 1.0, places=6)  # full batch reaches 75% >= 50%
        self.assertEqual(f["targets"]["0.9"]["coverage"], 0.0)  # never reaches 90%

    def test_no_gold(self):
        rows = [{"id": "a", "order": ["supports"], "probs": [1.0]}]
        self.assertEqual(sp.frontier(rows).get("note"), "no gold labels")

    def test_monotone_coverage_shrinks_with_target(self):
        rows = [row(str(i), [0.9 if i % 2 == 0 else 0.2, 0.05, 0.05], "supports") for i in range(10)]
        f = sp.frontier(rows, targets=(0.6, 0.9))["targets"]
        self.assertGreaterEqual(f["0.6"]["coverage"], f["0.9"]["coverage"])


if __name__ == "__main__":
    unittest.main()
