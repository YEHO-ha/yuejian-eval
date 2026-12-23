"""Balanced stress report tests (Issue#6 P2). python -m unittest test_stress_report"""
import unittest

from tools.stress_report import stress_report, wilson


def row(e, p, kind="hold", lang="zh"):
    return {"id": f"{e}-{p}-{kind}", "expected": e, "predicted": p, "kind": kind, "lang": lang}


class StressReportTest(unittest.TestCase):
    def test_perfect_balanced(self):
        rows = [row("supports", "supports"), row("refutes", "refutes"), row("insufficient", "insufficient")]
        r = stress_report(rows)
        self.assertEqual(r["accuracy"], 1.0)
        self.assertEqual(r["macro_F1"], 1.0)
        self.assertFalse(r["imbalanced"])

    def test_insufficient_bias_detected(self):
        # a set dominated by insufficient (legacy auto-stress) is flagged imbalanced
        rows = [row("insufficient", "insufficient") for _ in range(8)] + [row("refutes", "refutes")]
        r = stress_report(rows)
        self.assertTrue(r["imbalanced"])
        self.assertGreater(r["imbalance_ratio"], 1.5)

    def test_macro_not_fooled_by_majority(self):
        # always-insufficient trivially scores high accuracy on insufficient-heavy set, but macro low
        rows = [row("insufficient", "insufficient") for _ in range(9)] + [row("supports", "insufficient")]
        r = stress_report(rows)
        self.assertGreater(r["accuracy"], 0.8)
        self.assertLess(r["macro_F1"], 0.6)

    def test_wilson_bounds(self):
        lo, hi = wilson(8, 10)
        self.assertTrue(0 <= lo <= 0.8 <= hi <= 1.0)

    def test_by_kind_split(self):
        rows = [row("refutes", "refutes", "negation"), row("refutes", "insufficient", "negation")]
        r = stress_report(rows)
        self.assertEqual(r["by_kind"]["negation"]["n"], 2)
        self.assertEqual(r["by_kind"]["negation"]["acc"], 0.5)

    def test_accepts_gold_key(self):
        # version_regression-style rows use `gold`; stress_report must accept them too
        rows = [{"id": "1", "gold": "supports", "predicted": "supports"},
                {"id": "2", "gold": "refutes", "predicted": "refutes"}]
        r = stress_report(rows)
        self.assertEqual(r["n"], 2)
        self.assertEqual(r["accuracy"], 1.0)

    def test_confusion_and_error_direction(self):
        rows = ([row("refutes", "supports") for _ in range(3)]
                + [row("refutes", "refutes") for _ in range(7)]
                + [row("insufficient", "refutes")])
        r = stress_report(rows)
        self.assertEqual(r["errors"], 4)
        self.assertEqual(r["confusion"]["refutes"]["supports"], 3)
        self.assertEqual(r["confusion"]["refutes"]["refutes"], 7)
        self.assertEqual(r["top_error"], {"pair": "refutes->supports", "n": 3})
        # confusion row sums must equal label counts
        for lab, rowd in r["confusion"].items():
            self.assertEqual(sum(rowd.values()), r["label_counts"][lab])


if __name__ == "__main__":
    unittest.main()
