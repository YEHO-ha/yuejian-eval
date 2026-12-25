"""Tests for tools/pr_metrics.py - row-level AP reported together with equal-FPR F1."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "tools")
sys.path.insert(0, TOOLS)
import pr_metrics as pm  # noqa: E402

LABELS = ["supports", "refutes", "insufficient"]


def row(rid, gold, probs, order=None):
    return {"id": rid, "gold": gold, "order": order or list(LABELS), "probs": list(probs)}


class PrMetricsTest(unittest.TestCase):
    def test_perfect_separation_ap_and_eqfpr_are_one(self):
        # positive class "insufficient" is perfectly ranked above the others
        rows = [
            row("a", "insufficient", [0.05, 0.05, 0.90]),
            row("b", "insufficient", [0.10, 0.10, 0.80]),
            row("c", "supports", [0.10, 0.10, 0.20]),
            row("d", "refutes", [0.10, 0.10, 0.10]),
        ]
        m = pm.binary_metrics(rows, "insufficient", [0.05])
        self.assertAlmostEqual(m["ap"], 1.0, places=6)
        ep = m["equal_fpr"]["0.05"]
        self.assertAlmostEqual(ep["f1"], 1.0, places=6)
        self.assertAlmostEqual(ep["fpr"], 0.0, places=6)

    def test_ap_known_value(self):
        # probs 0.9(pos) 0.8(neg) 0.4(pos) 0.1(neg) -> AP = 0.5 + 0.5*(2/3) = 0.8333...
        rows = [
            row("p1", "insufficient", [0, 0, 0.9]),
            row("n1", "supports", [0, 0, 0.8]),
            row("p2", "insufficient", [0, 0, 0.4]),
            row("n2", "supports", [0, 0, 0.1]),
        ]
        m = pm.binary_metrics(rows, "insufficient", [0.05])
        self.assertAlmostEqual(m["ap"], 0.833333, places=5)

    def test_equal_fpr_differs_from_best_f1(self):
        # best F1 = .8 at FPR=.5, but at FPR<=.05 only the high-precision point survives (F1=2/3)
        rows = [
            row("p1", "insufficient", [0, 0, 0.90]),
            row("n1", "supports", [0, 0, 0.85]),
            row("p2", "insufficient", [0, 0, 0.50]),
            row("n2", "supports", [0, 0, 0.20]),
        ]
        m = pm.binary_metrics(rows, "insufficient", [0.05])
        self.assertAlmostEqual(m["best_f1"]["f1"], 0.8, places=6)
        self.assertAlmostEqual(m["best_f1"]["fpr"], 0.5, places=6)
        ep = m["equal_fpr"]["0.05"]
        self.assertAlmostEqual(ep["f1"], 2.0 / 3.0, places=6)
        self.assertAlmostEqual(ep["fpr"], 0.0, places=6)
        self.assertFalse(ep["exceeded"])

    def test_equal_fpr_exceeded_flag_when_budget_unreachable(self):
        # only negative has highest score, so even the top threshold has FPR=.5 > .05
        rows = [
            row("n1", "supports", [0, 0, 0.90]),
            row("p1", "insufficient", [0, 0, 0.60]),
        ]
        m = pm.binary_metrics(rows, "insufficient", [0.05])
        ep = m["equal_fpr"]["0.05"]
        self.assertTrue(ep["exceeded"])
        self.assertGreater(ep["fpr"], 0.05)

    def test_missing_probs_skipped_and_counted(self):
        rows = [
            row("a", "insufficient", [0, 0, 0.9]),
            {"id": "b", "gold": "insufficient", "order": list(LABELS), "probs": None},
            {"id": "c", "gold": "support"},  # no order/probs at all
        ]
        m = pm.binary_metrics(rows, "insufficient", [0.05])
        self.assertEqual(m["n"], 1)
        self.assertEqual(m["skipped_no_probs"], 2)

    def test_no_positives_ap_is_none_not_zero(self):
        rows = [
            row("a", "supports", [0.7, 0.2, 0.1]),
            row("b", "refutes", [0.1, 0.8, 0.1]),
        ]
        m = pm.binary_metrics(rows, "insufficient", [0.05])
        self.assertIsNone(m["ap"])
        self.assertIsNone(m["equal_fpr"]["0.05"])  # no recall defined -> no equal-FPR point

    def test_no_negatives_ap_defined_but_fpr_none(self):
        rows = [
            row("a", "insufficient", [0, 0, 0.9]),
            row("b", "insufficient", [0, 0, 0.3]),
        ]
        m = pm.binary_metrics(rows, "insufficient", [0.05])
        self.assertAlmostEqual(m["ap"], 1.0, places=6)
        self.assertIsNone(m["equal_fpr"]["0.05"])  # no negatives -> FPR undefined

    def test_macro_reports_all_classes(self):
        rows = [
            row("a", "supports", [0.8, 0.1, 0.1]),
            row("b", "refutes", [0.1, 0.8, 0.1]),
            row("c", "insufficient", [0.1, 0.1, 0.8]),
            row("d", "supports", [0.7, 0.2, 0.1]),
            row("e", "refutes", [0.2, 0.6, 0.2]),
        ]
        rep = pm.macro_metrics(rows, [0.05])
        self.assertEqual(rep["macro"]["classes"], sorted(LABELS))
        self.assertIsNotNone(rep["macro"]["macro_ap"])
        self.assertGreaterEqual(rep["macro"]["macro_ap"], 0.0)
        self.assertLessEqual(rep["macro"]["macro_ap"], 1.0)

    def test_cli_gate_fires(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                # negative outranks the single positive -> AP ~ 0.5, so the 0.99 gate must fire
                for r in [row("a", "supports", [0.2, 0.5, 0.3]), row("b", "refutes", [0.5, 0.2, 0.3])]:
                    fh.write(json.dumps(r) + "\n")
            rc = pm.main(["--probs", p, "--positive", "supports", "--fail-on-ap-below", "0.99"])
            self.assertEqual(rc, 1)

    def test_cli_empty_input_exit_2(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "e.jsonl")
            open(p, "w").close()
            self.assertEqual(pm.main(["--probs", p, "--positive", "supports"]), 2)


if __name__ == "__main__":
    unittest.main()
