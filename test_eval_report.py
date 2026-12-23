# -*- coding: utf-8 -*-
"""Tests for eval_report (prob dump -> offline HTML evaluation dashboard)."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from tools import eval_report as er  # noqa: E402

LAB = ["supports", "refutes", "insufficient"]


def _probs(items):
    return [{"id": i, "gold": g, "order": LAB, "probs": p} for i, g, p in items]


class EvalReportTest(unittest.TestCase):
    def test_build_spec_with_domain(self):
        probs = _probs([
            ("a", "supports", [0.9, 0.05, 0.05]),
            ("b", "refutes", [0.8, 0.1, 0.1]),   # wrong
            ("c", "supports", [0.95, 0.03, 0.02]),
        ])
        data = [{"id": "a", "domain": "X"}, {"id": "b", "domain": "X"}, {"id": "c", "domain": "Y"}]
        spec, m = er.build_spec(probs, data, by="domain", mode="argmax")
        self.assertAlmostEqual(m["acc"], round(2 / 3, 4), places=4)
        types = [b["type"] for b in spec["blocks"]]
        self.assertEqual(types, ["text", "table", "bars", "table", "bars"])
        strat_table = [b for b in spec["blocks"] if b["title"] == "Stratified by domain"][0]
        self.assertEqual(len(strat_table["rows"]), 2)  # X, Y

    def test_render_offline_no_network(self):
        probs = _probs([("a", "supports", [0.9, 0.05, 0.05])])
        spec, _ = er.build_spec(probs)
        html = er.write_report(spec, os.path.join(tempfile.mkdtemp(), "r.html"))
        text = open(str(html), encoding="utf-8").read()
        self.assertIn("<table", text)
        self.assertIn("<svg", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_cli_end_to_end(self):
        d = tempfile.mkdtemp()
        pp = os.path.join(d, "p.jsonl")
        dp = os.path.join(d, "d.jsonl")
        with open(pp, "w", encoding="utf-8") as fh:
            for r in _probs([("a", "supports", [0.9, 0.05, 0.05]),
                             ("b", "refutes", [0.2, 0.7, 0.1]),
                             ("c", "supports", [0.6, 0.3, 0.1])]):
                fh.write(json.dumps(r) + "\n")
        with open(dp, "w", encoding="utf-8") as fh:
            for r in [{"id": "a", "domain": "X"}, {"id": "b", "domain": "X"}, {"id": "c", "domain": "Y"}]:
                fh.write(json.dumps(r) + "\n")
        out = os.path.join(d, "r.html")
        rc = er.main(["--probs", pp, "--data", dp, "--by", "domain", "--mode", "binary", "--out", out])
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(out))
        self.assertIn("<svg", open(out, encoding="utf-8").read())

    def test_accuracy_ci(self):
        probs = _probs([("a", "supports", [0.9, 0.05, 0.05]),
                        ("b", "refutes", [0.8, 0.1, 0.1]),   # argmax supports -> wrong
                        ("c", "supports", [0.95, 0.03, 0.02])])
        spec, m = er.build_spec(probs)
        self.assertIsNotNone(m["acc_ci"])
        lo, hi = m["acc_ci"]
        self.assertLessEqual(lo, m["acc"])
        self.assertGreaterEqual(hi, m["acc"])
        self.assertTrue(0.0 <= lo <= 1.0 and 0.0 <= hi <= 1.0)
        # CI row present in the overall table
        tbl = [b for b in spec["blocks"] if b.get("title") == "Overall metrics"][0]
        self.assertTrue(any("95% CI" in str(r[0]) for r in tbl["rows"]))

    def test_no_gold_graceful(self):
        probs = [{"id": "a", "order": LAB, "probs": [0.9, 0.05, 0.05]}]  # no gold
        spec, m = er.build_spec(probs)
        self.assertNotIn("acc", m)
        self.assertEqual(spec["blocks"][0]["type"], "text")


if __name__ == "__main__":
    unittest.main()
