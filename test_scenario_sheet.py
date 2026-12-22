"""scenario_sheet: one page that answers 'which scenario is weak' and 'how much can be auto-filed'."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import scenario_sheet as ss  # noqa: E402

PROBS = os.path.join(HERE, "examples", "stress_tasks", "probs600.jsonl")
META = os.path.join(HERE, "examples", "stress_tasks", "task_pairs_600.jsonl")


def _row(rid, gold, pred, conf=0.9, shape=None):
    rest = (1 - conf) / 2
    probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
             "insufficient": [rest, rest, conf]}[pred]
    r = {"id": rid, "gold": gold, "order": ["supports", "refutes", "insufficient"], "probs": probs}
    if shape:
        r["shape"] = shape
    return r


class AnalyseTest(unittest.TestCase):
    def test_abstention_never_enters_the_auto_file_band(self):
        rows = [_row("1", "supports", "supports", 0.99), _row("2", "supports", "insufficient", 0.99)]
        res = ss.analyse(rows, conf=0.9, margin=0.5)
        self.assertEqual(res["auto_n"], 1)          # the confident abstention is not auto-filed
        self.assertEqual(res["auto_acc"], 1.0)
        self.assertEqual(res["human_n"], 1)

    def test_low_margin_is_not_auto_filed(self):
        rows = [{"id": "1", "gold": "supports", "order": ["supports", "refutes", "insufficient"],
                 "probs": [0.5, 0.45, 0.05]}]
        res = ss.analyse(rows, conf=0.4, margin=0.5)
        self.assertEqual(res["auto_n"], 0)

    def test_per_shape_and_confusion_add_up(self):
        rows = [_row("1", "supports", "supports", 0.95, "qa"), _row("2", "refutes", "supports", 0.95, "qa"),
                _row("3", "insufficient", "insufficient", 0.95, "table")]
        res = ss.analyse(rows)
        self.assertEqual(res["per_shape"]["qa"]["n"], 2)
        self.assertEqual(res["per_shape"]["qa"]["acc"], 0.5)
        self.assertEqual(res["confusion"]["refutes"]["supports"], 1)
        self.assertEqual(res["confusion"]["insufficient"]["insufficient"], 1)

    def test_reliability_has_ten_bins_and_ece_in_range(self):
        rows = [_row(str(i), "supports", "supports", 0.55 + 0.04 * i) for i in range(10)]
        res = ss.analyse(rows)
        self.assertEqual(len(res["reliability"]), 10)
        self.assertGreaterEqual(res["ece"], 0.0)
        self.assertLessEqual(res["ece"], 1.0)

    def test_queue_is_the_least_confident_first(self):
        rows = [_row("sure", "supports", "supports", 0.99), _row("unsure", "supports", "supports", 0.4),
                _row("mid", "supports", "supports", 0.7)]
        res = ss.analyse(rows)
        self.assertEqual(res["queue"][0]["id"], "unsure")
        self.assertEqual(res["queue"][-1]["id"], "sure")


class RealSheetTest(unittest.TestCase):
    def test_real_600_pairs_render_offline(self):
        if not os.path.exists(PROBS):
            self.skipTest("fixtures missing")
        with tempfile.TemporaryDirectory() as td:
            out = ss.run(PROBS, META, 0.90, 0.50, td)
            self.assertEqual(out["n"], 600)
            self.assertAlmostEqual(out["accuracy"], 0.805, places=3)
            self.assertEqual(set(out["per_shape"]), {"qa_short", "summary_para", "table_kv"})
            html = open(out["html"], encoding="utf-8").read()
            self.assertNotIn("http://", html)
            self.assertNotIn("https://", html)
            self.assertNotIn("<script", html)
            self.assertIn("各场景", html)
            self.assertIn("人工队列预览", html)
            self.assertTrue(os.path.exists(out["json"]))


if __name__ == "__main__":
    unittest.main()
