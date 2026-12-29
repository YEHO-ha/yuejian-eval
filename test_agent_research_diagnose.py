# -*- coding: utf-8 -*-
import unittest

from agent.research_diagnose import (compare_models, false_alarm_audit,
                                    fpr_operating_points, protocol_audit)


class ResearchDiagnoseTest(unittest.TestCase):
    def test_paired_fix_regress(self):
        a = [{"id": "1", "gold": "supports", "prediction": "refutes"},
             {"id": "2", "gold": "supports", "prediction": "supports"},
             {"id": "3", "gold": "refutes", "prediction": "refutes"},
             {"id": "4", "gold": "refutes", "prediction": "refutes"}]
        b = [{"id": "1", "gold": "supports", "prediction": "supports"},
             {"id": "2", "gold": "supports", "prediction": "refutes"},
             {"id": "3", "gold": "refutes", "prediction": "refutes"},
             {"id": "4", "gold": "refutes", "prediction": "refutes"}]
        out = compare_models({"a": a, "b": b})
        self.assertEqual(out["pairwise"]["a->b"]["fixed"], 1)
        self.assertEqual(out["pairwise"]["a->b"]["regressed"], 1)
        self.assertEqual(out["pairwise"]["a->b"]["net"], 0)
        self.assertIn("mcnemar_exact_p", out["pairwise"]["a->b"])

    def test_protocol_mismatch(self):
        out = protocol_audit({"h0": {"max_length": 4096, "calibration_max_length": 2048,
                                     "positive_label": 1, "template": "x"},
                              "l24": {"max_length": 2048, "calibration_max_length": 2048,
                                      "positive_label": 1, "template": "x"}})
        self.assertEqual(out["status"], "mismatch")
        self.assertTrue(any(m["field"] == "max_length" for m in out["mismatches"]))

    def test_false_alarm_answer_copy(self):
        rows = [{"id": "c1", "answer": "Computational complexity theory",
                 "gold_spans": [], "spans": [{"start": 0, "end": 30, "text": "Computational complexity theory"}]},
                {"id": "c2", "answer": "x", "gold_spans": [], "spans": []}]
        out = false_alarm_audit(rows)
        self.assertEqual(out["n_clean"], 2)
        self.assertEqual(out["n_false_alarm_rows"], 1)
        self.assertEqual(out["exact_answer_match_rows"], 1)
        self.assertEqual(out["one_word_span_rows"], 0)

    def test_fpr_curve_and_blocked_without_scores(self):
        rows = [{"id": "1", "gold": 0, "score": 0.9}, {"id": "2", "gold": 0, "score": 0.1},
                {"id": "3", "gold": 1, "score": 0.8}, {"id": "4", "gold": 1, "score": 0.2}]
        out = fpr_operating_points(rows, budgets=(0.5,))
        self.assertEqual(out["status"], "ok")
        self.assertEqual(len(out["operating_points"]), 1)
        blocked = fpr_operating_points([{"id": "1", "gold": 0, "score": None}])
        self.assertEqual(blocked["status"], "blocked_no_continuous_scores")


if __name__ == "__main__":
    unittest.main()
