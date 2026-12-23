"""Tests for tools/real_backend_check.py — the reusable real-backend end-to-end checker.

Uses the deterministic StubAdapter so these run with no torch/transformers. Verifies the plumbing
(samples -> predictions -> summary -> report json/html -> independent recompute) and that the
software's own metrics agree field-for-field with an independent relation recompute.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import real_backend_check as rbc  # noqa: E402

SAMPLES = os.path.join(HERE, "examples", "v6_canto", "samples.jsonl")


class RealBackendCheckTest(unittest.TestCase):
    def test_stub_end_to_end(self):
        td = tempfile.mkdtemp(prefix="rbc_")
        v = rbc.run(SAMPLES, rbc.StubAdapter(), td, limit=12)
        self.assertTrue(v["match"], v)
        self.assertTrue(v["per_class_match"], v)
        self.assertEqual(v["n"], 12)
        self.assertEqual(v["completed"], 12)
        for f in ("preds.jsonl", "report.json", "report.html"):
            self.assertTrue(os.path.exists(os.path.join(td, f)), f)
        rep = json.loads(open(os.path.join(td, "report.json"), encoding="utf-8").read())
        for k in ("total", "coverage", "macro_f1", "per_class"):
            self.assertIn(k, rep)
        with open(os.path.join(td, "report.html"), encoding="utf-8") as fh:
            html_txt = fh.read()
        self.assertNotIn("http://", html_txt)
        self.assertNotIn("https://", html_txt)
        with open(os.path.join(td, "preds.jsonl"), encoding="utf-8") as fh:
            preds = [json.loads(l) for l in fh if l.strip()]
        self.assertEqual(len(preds), 12)

    def test_recompute_math(self):
        samples = {"a": {"reference": {"relation": "supports"}},
                   "b": {"reference": {"relation": "refutes"}},
                   "c": {"reference": {"relation": "insufficient"}}}
        preds = {"a": {"status": "completed", "relation": "supports"},
                 "b": {"status": "completed", "relation": "supports"},   # wrong
                 "c": {"status": "completed", "relation": "insufficient"}}
        r = rbc.relation_recompute(samples, preds)
        self.assertEqual((r["completed"], r["correct"]), (3, 2))
        self.assertAlmostEqual(r["accuracy"], round(2 / 3, 4), places=4)
        # per-class f1: sup tp1/fp1/fn0=.6667, ref 0, ins 1 -> mean .5556
        self.assertAlmostEqual(r["macro_f1"], round((2 * 1 / (1 + 2) + 0 + 1) / 3, 6), places=6)

    def test_unknown_or_incomplete_excluded(self):
        samples = {"a": {"reference": {"relation": "supports"}}, "u": {"reference": {}}}
        preds = {"a": {"status": "completed", "relation": "supports"},
                 "u": {"status": "completed", "relation": "supports"}}
        r = rbc.relation_recompute(samples, preds)
        self.assertEqual(r["completed"], 1)          # unknown-gold row excluded from scoring
        self.assertAlmostEqual(r["accuracy"], 1.0, places=6)

    def test_exactly_one_adapter_required(self):
        with self.assertRaises(SystemExit):
            rbc.main(["--samples", SAMPLES, "--out-dir", tempfile.mkdtemp()])


if __name__ == "__main__":
    unittest.main()
