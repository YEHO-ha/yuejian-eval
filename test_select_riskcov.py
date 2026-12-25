"""Tests for tools/select_riskcov.py (selective-abstention risk-coverage, ML-free)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import select_riskcov as SR  # noqa: E402
import rel_evid_stress as R  # noqa: E402


def _cov_table(rows):
    return {str(r["id"]): [R.coverage(r["claim"], c["text"]) for c in r["candidates"]] for r in rows}


class TestRiskCov(unittest.TestCase):
    def test_precision_and_monotone(self):
        rows = R.synthetic_demo(n=40, seed=7, n_distract=4)
        table = _cov_table(rows)
        recs, err = SR._records(rows, table)
        self.assertEqual(err, 0)
        self.assertEqual(len(recs), 40)
        prec = sum(1 for x in recs if x[1]) / 40.0
        res = SR.riskcov(rows, table, [100, 50, 10], 0.95)
        self.assertAlmostEqual(res["overall"]["precision"], round(prec, 4), places=4)
        self.assertAlmostEqual(res["by_coverage"][100]["precision"], round(prec, 4), places=4)
        # lower coverage -> precision must not decrease (accepting only most-confident)
        self.assertGreaterEqual(res["by_coverage"][10]["precision"], res["by_coverage"][100]["precision"])
        self.assertGreaterEqual(res["by_coverage"][50]["precision"], res["by_coverage"][100]["precision"])

    def test_error_rows_counted(self):
        rows = R.synthetic_demo(n=10, seed=3, n_distract=2)
        table = _cov_table(rows)
        # drop one row's scores and shorten another -> both counted as errors
        some = list(table.keys())
        table.pop(some[0])
        table[some[1]] = table[some[1]][:-1]
        res = SR.riskcov(rows, table, [100, 50], 0.95)
        self.assertEqual(res["errors"], 2)
        self.assertEqual(res["n"], 8)

    def test_gate_structure(self):
        rows = R.synthetic_demo(n=40, seed=11, n_distract=4)
        res = SR.riskcov(rows, _cov_table(rows), [100, 80, 60, 40, 20], 0.90)
        g = res["gate"]
        if g is not None:
            self.assertIn(g["coverage"], [100, 80, 60, 40, 20])
            self.assertGreaterEqual(g["precision"], 0.90)


class TestCli(unittest.TestCase):
    def test_cli_demo_writes_json_and_html(self):
        with tempfile.TemporaryDirectory() as d:
            oj = os.path.join(d, "r.json")
            oh = os.path.join(d, "r.html")
            p = subprocess.run([sys.executable, os.path.join(HERE, "tools", "select_riskcov.py"),
                                "--demo", "--coverage", "100,50,10", "--out", oj, "--html", oh],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(os.path.exists(oj) and os.path.exists(oh))
            meta = json.loads(p.stdout)
            self.assertIn("coverage", meta["selectors"])
            with open(oh, encoding="utf-8") as f:
                doc = f.read()
            self.assertIn("<svg", doc)
            self.assertIn("覆盖率", doc)


if __name__ == "__main__":
    unittest.main()
