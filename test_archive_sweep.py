import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import archive_sweep as asw  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def row(i, p, gold):
    return {"id": i, "order": ORDER, "probs": p, "gold": gold}


class ArchiveSweepTest(unittest.TestCase):
    def test_binary_renormalises(self):
        rows = [row("a", [0.45, 0.05, 0.50], "supports"),   # binary -> supports conf .90
                row("b", [0.02, 0.48, 0.50], "insufficient")]  # binary -> refutes
        s = asw.scored(rows, "binary")
        self.assertEqual(s[0]["label"], "supports")
        self.assertAlmostEqual(s[0]["conf"], 0.9, places=6)
        self.assertEqual(s[1]["label"], "refutes")

    def test_argmax_keeps_insufficient(self):
        rows = [row("a", [0.45, 0.05, 0.50], "supports")]
        self.assertEqual(asw.scored(rows, "argmax")[0]["label"], "insufficient")

    def test_sweep_monotone_and_recommend(self):
        rows = [row("a", [0.95, 0.03, 0.02], "supports"),
                row("b", [0.90, 0.06, 0.04], "supports"),
                row("c", [0.33, 0.34, 0.33], "refutes")]
        res = asw.sweep(rows, "binary")
        covs = [r["coverage"] for r in res["table"]]
        self.assertEqual(covs, sorted(covs, reverse=True))  # coverage decreases with threshold
        best = asw.recommend(res, 1.0)
        self.assertIsNotNone(best)
        self.assertGreaterEqual(best["auto_acc"], 1.0)
        # unreachable target for a fully wrong model
        bad = asw.sweep([row("x", [0.9, 0.1, 0.0], "refutes")], "binary")
        self.assertIsNone(asw.recommend(bad, 1.0))


if __name__ == "__main__":
    unittest.main()
