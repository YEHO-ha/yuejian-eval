"""Multi-rater agreement, gold assembly and sampling plan (G5)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import agreement as ag  # noqa: E402

L = ag.LABELS


class FleissTest(unittest.TestCase):
    def test_perfect_agreement_is_one(self):
        s = {"A": {"1": "supports", "2": "refutes"}, "B": {"1": "supports", "2": "refutes"},
             "C": {"1": "supports", "2": "refutes"}}
        rep = ag.fleiss(s)
        self.assertEqual(rep["fleiss_kappa"], 1.0)
        self.assertEqual(rep["n_items"], 2)
        self.assertEqual(rep["n_raters"], 3)

    def test_variable_raters_per_item(self):
        s = {"A": {"1": "supports", "2": "refutes"}, "B": {"1": "supports"},
             "C": {"2": "insufficient"}}
        rep = ag.fleiss(s)
        # item 1: A+B agree; item 2: B vs C disagree -> both usable, kappa below 1
        self.assertEqual(rep["n_items"], 2)
        self.assertLess(rep["fleiss_kappa"], 1.0)
        self.assertEqual(rep["per_class"]["supports"]["items_called"], 1)

    def test_no_usable_item(self):
        rep = ag.fleiss({"A": {"1": "supports"}, "B": {"2": "refutes"}})
        self.assertIsNone(rep["fleiss_kappa"])
        self.assertEqual(rep["n_items"], 0)


class DisagreementAndGoldTest(unittest.TestCase):
    def test_disagreements_flag_ties(self):
        s = {"A": {"1": "supports", "2": "supports", "3": "refutes"},
             "B": {"1": "refutes", "2": "supports", "3": "insufficient"},
             "C": {"1": "insufficient", "2": "supports", "3": "supports"}}
        dis = ag.disagreements(s)
        ids = [d["id"] for d in dis]
        self.assertIn("1", ids)
        self.assertNotIn("2", ids)          # unanimous 3-0
        tie = [d for d in dis if d["id"] == "1"][0]
        self.assertTrue(tie["unresolved_tie"])

    def test_majority_gold_keeps_ties_out(self):
        s = {"A": {"1": "supports", "2": "refutes", "3": "supports"},
             "B": {"1": "supports", "2": "insufficient", "3": "refutes"},
             "C": {"1": "refutes", "2": "insufficient", "3": "insufficient"}}
        gold, unresolved = ag.majority_gold(s, min_agree=2)
        got = {g["id"]: g["gold"] for g in gold}
        self.assertEqual(got["1"], "supports")      # 2-1
        self.assertEqual(got["2"], "insufficient")  # 2-1
        self.assertNotIn("3", got)                  # 1-1-1 tie
        self.assertEqual([u["id"] for u in unresolved], ["3"])
        self.assertEqual(unresolved[0]["reason"], "tie")

    def test_min_agree_three_requires_unanimity(self):
        s = {"A": {"1": "supports"}, "B": {"1": "supports"}, "C": {"1": "refutes"}}
        gold, unresolved = ag.majority_gold(s, min_agree=3)
        self.assertEqual(gold, [])
        self.assertEqual(len(unresolved), 1)


class ModelVsGoldTest(unittest.TestCase):
    def test_kappa_and_per_class(self):
        preds = {"1": "supports", "2": "refutes", "3": "insufficient", "4": "supports"}
        gold = {"1": "supports", "2": "supports", "3": "insufficient", "4": "refutes"}
        rep = ag.model_vs_gold(preds, gold)
        self.assertEqual(rep["n_common"], 4)
        self.assertEqual(rep["accuracy"], 0.5)
        self.assertEqual(rep["per_class"]["supports"]["precision"], 0.5)
        self.assertEqual(rep["per_class"]["insufficient"]["recall"], 1.0)


class PlanTest(unittest.TestCase):
    def test_plan_returns_a_recommendation_whose_ci_fits(self):
        rep = ag.plan(0.7, 0.10, sims=40, grid=(30, 80, 200))
        self.assertIsNotNone(rep["recommended_n"])
        row = [r for r in rep["grid"] if r["n"] == rep["recommended_n"]][0]
        self.assertLessEqual(row["mean_half_width"], 0.10)
        # the simulated kappa should land near the request
        self.assertLess(abs(row["mean_kappa"] - 0.7), 0.08)

    def test_tighter_requirement_needs_more_items(self):
        loose = ag.plan(0.7, 0.15, sims=30, grid=(30, 80, 200, 500))
        tight = ag.plan(0.7, 0.05, sims=30, grid=(30, 80, 200, 500))
        self.assertLessEqual(loose["recommended_n"], tight["recommended_n"])


if __name__ == "__main__":
    unittest.main()
