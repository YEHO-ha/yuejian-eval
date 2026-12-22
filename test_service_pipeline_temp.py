import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def row(i, p, gold):
    return {"id": i, "order": ORDER, "probs": p, "gold": gold}


class TemperatureTest(unittest.TestCase):
    def test_identity_at_one(self):
        rows = [row("a", [0.4, 0.3, 0.3], "supports")]
        self.assertEqual(sp.temperature(rows, 1.0), rows)

    def test_sharpening_raises_top_and_renormalises(self):
        r = sp.temperature([row("a", [0.9, 0.06, 0.04], "supports")], 0.7)[0]
        self.assertAlmostEqual(sum(r["probs"]), 1.0, places=9)
        self.assertGreater(r["probs"][0], 0.9)

    def test_softening_lowers_top(self):
        r = sp.temperature([row("a", [0.9, 0.06, 0.04], "supports")], 1.5)[0]
        self.assertLess(r["probs"][0], 0.9)
        self.assertAlmostEqual(sum(r["probs"]), 1.0, places=9)

    def test_sharpening_changes_archive_coverage(self):
        rows = [row("a", [0.92, 0.05, 0.03], "supports"), row("b", [0.5, 0.4, 0.1], "refutes")]
        cov1 = sp.run(rows, 0.95, 0.5)["auto"]["coverage"]
        cov2 = sp.run(sp.temperature(rows, 0.7), 0.95, 0.5)["auto"]["coverage"]
        self.assertEqual(cov1, 0.0)
        self.assertGreater(cov2, 0.0)


if __name__ == "__main__":
    unittest.main()
