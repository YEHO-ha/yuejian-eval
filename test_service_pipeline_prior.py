import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import service_pipeline as sp  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")
PRI = {"supports": 0.333, "refutes": 0.231, "insufficient": 0.435}


def row(i, p, gold):
    return {"id": i, "order": ORDER, "probs": p, "gold": gold}


class ApplyPriorTest(unittest.TestCase):
    def test_tau_zero_is_identity(self):
        rows = [row("a", [0.4, 0.3, 0.3], "supports")]
        self.assertEqual(sp.apply_prior(rows, PRI, 0) , rows)

    def test_renormalises(self):
        out = sp.apply_prior([row("a", [0.4, 0.3, 0.3], "supports")], PRI, 1.5)[0]
        self.assertAlmostEqual(sum(out["probs"]), 1.0, places=9)
        self.assertEqual(out["order"], ORDER)

    def test_correction_changes_hard_case(self):
        # insufficient .45 (prior .435) vs supports .40 (prior .333) -> supports should win after correction
        rows = [row("a", [0.40, 0.15, 0.45], "supports")]
        base = sp.run(rows)["model_acc"]
        fixed = sp.run(sp.apply_prior(rows, PRI, 1.5))["model_acc"]
        self.assertEqual(base, 0.0)
        self.assertEqual(fixed, 1.0)


if __name__ == "__main__":
    unittest.main()
