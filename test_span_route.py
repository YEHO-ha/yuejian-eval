"""Tests for tools/span_route.py (rule-primary / model-gated span routing).

Real fixture: examples/num_slot/chars_yue_mis_870.jsonl - 870 rows of the Cantonese numeric-misattribution set with the
L27 3-seed character scores merged in, so both the rule and the model are real.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import span_route as sr  # noqa: E402

DATA = os.path.join(HERE, "examples", "num_slot", "chars_yue_mis_870.jsonl")


class RouteUnitTest(unittest.TestCase):
    def test_rule_wins_when_it_fires(self):
        row = {"id": "a", "answer": "喺1989年", "evidence": "喺1992年",
               "scores": [0.99, 0.99, 0.99, 0.99, 0.99]}
        spans, src = sr.route_row(row, gate=0.95)
        self.assertEqual(src, "rule")
        self.assertEqual(spans, [(1, 5)])

    def test_model_is_used_only_above_the_gate(self):
        row = {"id": "b", "answer": "甲乙丙", "evidence": "甲乙丙", "scores": [0.1, 0.97, 0.1]}
        self.assertEqual(sr.route_row(row, gate=0.95), ([(1, 2)], "model"))
        self.assertEqual(sr.route_row(row, gate=0.99), ([], "none"))

    def test_silent_rule_and_low_confidence_abstains(self):
        row = {"id": "c", "answer": "甲乙", "evidence": "甲乙", "scores": [0.60, 0.60]}
        self.assertEqual(sr.route_row(row, gate=0.95), ([], "none"))

    def test_char_score_runs(self):
        self.assertEqual(sr.spans_from_char_scores([0.1, 0.9, 0.9, 0.2], 0.5), [(1, 3)])
        self.assertEqual(sr.spans_from_char_scores([], 0.5), [])


class RealRouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = sr.load(DATA)
        cls.rep = sr.audit(cls.rows, gate=0.95, thr=0.5)

    def test_fixture_shape(self):
        self.assertEqual(len(self.rows), 870)
        self.assertTrue(all("evidence" in r for r in self.rows))
        self.assertEqual(sum(1 for r in self.rows if r.get("gold_spans")), 435)

    def test_gated_route_matches_the_rule_and_keeps_false_alarms_at_zero(self):
        rep = self.rep
        self.assertGreaterEqual(rep["char"]["f1"], 0.99)
        self.assertEqual(rep["row_false_alarm_neg"], 0.0)
        self.assertEqual(rep["row_detect_pos"], 1.0)
        self.assertEqual(rep["sources"]["model"], 0)

    def test_model_only_is_much_weaker_and_fires_on_clean_rows(self):
        # the honest contrast that motivates the tool: the model's own F1 is lower and it fires on most clean rows
        self.assertLess(self.rep["model_only_char"]["f1"], 0.75)
        naive = sr.audit(self.rows, gate=0.0)      # fall back to the model on every silent row
        self.assertGreater(naive["row_false_alarm_neg"], 0.5)
        self.assertLess(naive["char"]["f1"], self.rep["char"]["f1"])

    def test_cli_pred_out_feeds_span_eval(self):
        with tempfile.TemporaryDirectory() as td:
            pred = os.path.join(td, "p.jsonl")
            js = os.path.join(td, "r.json")
            html = os.path.join(td, "r.html")
            proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "span_route.py"),
                                   "--data", DATA, "--pred-out", pred, "--json-out", js, "--out", html],
                                  capture_output=True, text=True, cwd=HERE)
            self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])
            rep = json.load(open(js, encoding="utf-8"))
            self.assertGreaterEqual(rep["char"]["f1"], 0.99)
            lines = [json.loads(l) for l in open(pred, encoding="utf-8")]
            self.assertEqual(len(lines), 870)
            self.assertTrue(all("source" in l and "spans" in l for l in lines))
            fired = [l for l in lines if l["spans"]]
            self.assertEqual(len(fired), 435)
            self.assertTrue(all(l["status"] == "completed" for l in fired))
            self.assertIn("span route", open(html, encoding="utf-8").read().lower())


if __name__ == "__main__":
    unittest.main()
