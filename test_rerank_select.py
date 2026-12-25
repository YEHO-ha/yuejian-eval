"""Tests for tools/rerank_select.py (pluggable external evidence-selector evaluation). ML-free."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import rerank_select as rr  # noqa: E402
import rel_evid_stress as rs  # noqa: E402


def _toy_rows():
    # correct candidate is at index 2 (NOT first) so a bad selector can diverge from coverage
    return [{"id": "r1", "claim": "alpha beta gamma", "gold": "supports", "candidates": [
        {"pid": "d0", "text": "omega sigma theta", "correct": False, "probs": [0.05, 0.9, 0.05]},
        {"pid": "d1", "text": "river market signal", "correct": False, "probs": [0.05, 0.9, 0.05]},
        {"pid": "c", "text": "alpha beta gamma delta", "correct": True, "probs": [0.7, 0.15, 0.15]},
    ]}]


class TestRerankSelect(unittest.TestCase):
    def test_demo_coverage_matches_self(self):
        rep = rr.evaluate(rr.synthetic_demo(), [1, 2, 5], rr._make_backend("coverage"), "coverage")
        self.assertEqual(rep["n"], 12)
        self.assertEqual(rep["errors"], 0)
        for K in ("1", "2", "5"):
            c = rep["curve"][K]
            self.assertEqual(c["oracle"], 1.0)
            self.assertEqual(c["coverage_selector_acc"], 1.0)
            # coverage backend as EXTERNAL must reproduce the coverage baseline exactly
            self.assertEqual(c["ext_selector_acc"], c["coverage_selector_acc"])
            self.assertEqual(c["ext_selected"], c["coverage_selected"])

    def test_coverage_baseline_consistent_with_rel_evid_stress(self):
        rows = rr.synthetic_demo()
        rep = rr.evaluate(rows, [2, 5], rr._make_backend("coverage"), "coverage")
        base = rs.run(rows, [2, 5])
        for K in ("2", "5"):
            self.assertAlmostEqual(rep["curve"][K]["coverage_selected"], base["curve"][K]["selected"], places=4)
            self.assertAlmostEqual(rep["curve"][K]["coverage_selector_acc"], base["curve"][K]["selector_acc"], places=4)

    def test_scores_backend_reproduces_coverage_on_demo(self):
        rows = rr.synthetic_demo()
        # precompute coverage scores per row -> inject via scores backend; must equal coverage baseline
        table = {}
        for r in rows:
            table[str(r["id"])] = [rs.coverage(r["claim"], c["text"]) for c in r["candidates"]]
        rep_inj = rr.evaluate(rows, [2, 5], ("__table__", table, None), "scores")
        rep_cov = rr.evaluate(rows, [2, 5], rr._make_backend("coverage"), "coverage")
        for K in ("2", "5"):
            self.assertEqual(rep_inj["curve"][K]["ext_selector_acc"], rep_cov["curve"][K]["coverage_selector_acc"])
            self.assertEqual(rep_inj["curve"][K]["ext_selected"], rep_cov["curve"][K]["coverage_selected"])

    def test_command_backend_diverges_from_coverage(self):
        # stub selector always ranks index 0 first -> on toy rows (correct at idx 2) it fails, coverage wins
        scorer = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8")
        scorer.write(
            "import sys, json\n"
            "for line in sys.stdin:\n"
            "    line=line.strip()\n"
            "    if not line: continue\n"
            "    o=json.loads(line); n=len(o['texts'])\n"
            "    print(json.dumps({'id':o['id'],'scores':[float(n-i) for i in range(n)]}))\n"
        )
        scorer.close()
        try:
            cmd = '"%s" "%s"' % (sys.executable, scorer.name)
            backend = rr._make_backend("command", cmd=cmd, rows=_toy_rows())
            rep = rr.evaluate(_toy_rows(), [3], backend, "command")
            c = rep["curve"]["3"]
            self.assertEqual(rep["n"], 1)
            self.assertEqual(c["coverage_selector_acc"], 1.0)   # coverage finds the covering candidate
            self.assertEqual(c["ext_selector_acc"], 0.0)        # bad selector picks idx0 -> wrong
        finally:
            os.unlink(scorer.name)

    def test_scores_errors_counted_not_scored(self):
        rows = _toy_rows()
        table = {"r1": [0.9]}  # wrong length (1 vs 3 candidates)
        rep = rr.evaluate(rows, [3], ("__table__", table, None), "scores")
        self.assertEqual(rep["errors"], 1)
        self.assertEqual(rep["n"], 0)  # a failure is never scored as a result


if __name__ == "__main__":
    unittest.main()
