import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import compare_models as cm  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")


def row(i, p, gold):
    return {"id": i, "order": ORDER, "probs": p, "gold": gold}


class CompareModelsTest(unittest.TestCase):
    def test_argmax_metrics(self):
        rows = [row("a", [0.8, 0.1, 0.1], "supports"), row("b", [0.1, 0.8, 0.1], "insufficient")]
        r = cm.score(rows, "argmax")
        self.assertAlmostEqual(r["acc"], 0.5, places=6)
        self.assertEqual(r["recall_supports"], 1.0)
        self.assertEqual(r["recall_insufficient"], 0.0)

    def test_binary_mode_drops_insufficient(self):
        rows = [row("a", [0.30, 0.10, 0.60], "supports")]
        r = cm.score(rows, "binary")
        self.assertEqual(r["acc"], 1.0)  # supports .75 vs refutes .25

    def test_prior_correction_changes_result(self):
        rows = [row("a", [0.40, 0.15, 0.45], "supports")]
        priors = {"supports": 0.333, "refutes": 0.231, "insufficient": 0.435}
        self.assertEqual(cm.score(rows, "argmax")["acc"], 0.0)
        self.assertEqual(cm.score(rows, "argmax", priors, 1.5)["acc"], 1.0)

    def test_coverage_at_conf(self):
        rows = [row("a", [0.95, 0.03, 0.02], "supports"), row("b", [0.34, 0.33, 0.33], "refutes")]
        r = cm.score(rows, "argmax", conf=0.9, margin=0.5)
        self.assertEqual(r["auto_n"], 1)
        self.assertAlmostEqual(r["coverage"], 0.5, places=6)

    def test_temperature_raises_coverage_without_changing_acc(self):
        rows = [row("a", [0.92, 0.05, 0.03], "supports"), row("b", [0.6, 0.3, 0.1], "refutes")]
        base = cm.score(rows, "argmax", conf=0.95)
        sharp = cm.score(rows, "argmax", conf=0.95, temp=0.5)
        self.assertEqual(base["acc"], sharp["acc"])
        self.assertEqual(base["auto_n"], 0)
        self.assertGreater(sharp["auto_n"], 0)


if __name__ == "__main__":
    unittest.main()
