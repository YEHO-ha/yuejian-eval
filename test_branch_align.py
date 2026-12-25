"""Tests for tools/branch_align.py (milestone B: same-reference/denominator alignment + net verdict).

ML-free: feeds small fixtures and checks the same-denominator intersection, per-branch accuracy, and
the paired McNemar net_fix / net_harm / inconclusive verdicts.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import branch_align as ba  # noqa: E402


def dump(rows):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x.jsonl")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return p


class TestBranchAlign(unittest.TestCase):
    def test_intersection_denominator(self):
        gold = dump([{"id": "a", "relation": "supports"}, {"id": "b", "relation": "refutes"},
                     {"id": "c", "relation": "supports"}])
        p1 = dump([{"id": "a", "pred": "supports"}, {"id": "b", "pred": "supports"}, {"id": "c", "pred": "supports"}])
        p2 = dump([{"id": "a", "pred": "supports"}, {"id": "b", "pred": "supports"}])  # missing c
        rep = ba.align(ba.load_gold(gold), {"p1": ba.load_preds(p1), "p2": ba.load_preds(p2)})
        self.assertEqual(rep["n"], 2)  # c dropped (not covered by p2)

    def test_net_fix_verdict(self):
        gold = dump([{"id": str(i), "relation": "supports"} for i in range(60)])
        base = dump([{"id": str(i), "pred": "refutes"} for i in range(60)])          # 0 correct
        sel = dump([{"id": str(i), "pred": "supports"} for i in range(55)] +         # 55 correct
                   [{"id": str(i), "pred": "refutes"} for i in range(55, 60)])
        rep = ba.align(ba.load_gold(gold), {"base": ba.load_preds(base), "sel": ba.load_preds(sel)})
        pair = rep["pairs"][0]
        self.assertEqual(pair["onlyB_correct"], 55)
        self.assertEqual(pair["onlyA_correct"], 0)
        self.assertTrue(pair["verdict"].startswith("net_fix"))

    def test_inconclusive_on_tie(self):
        gold = dump([{"id": str(i), "relation": "supports"} for i in range(4)])
        a = dump([{"id": "0", "pred": "supports"}, {"id": "1", "pred": "refutes"},
                  {"id": "2", "pred": "supports"}, {"id": "3", "pred": "refutes"}])
        b = dump([{"id": "0", "pred": "refutes"}, {"id": "1", "pred": "supports"},
                  {"id": "2", "pred": "supports"}, {"id": "3", "pred": "refutes"}])
        rep = ba.align(ba.load_gold(gold), {"A": ba.load_preds(a), "B": ba.load_preds(b)})
        self.assertEqual(rep["pairs"][0]["verdict"], "inconclusive")

    def test_coverage_and_full_denominator(self):
        # p2 is missing c -> intersection is a paired diagnostic, NOT the system metric.
        gold = dump([{"id": "a", "relation": "supports"}, {"id": "b", "relation": "refutes"},
                     {"id": "c", "relation": "supports"}])
        p1 = dump([{"id": "a", "pred": "supports"}, {"id": "b", "pred": "supports"},
                   {"id": "c", "pred": "supports"}])
        p2 = dump([{"id": "a", "pred": "supports"}, {"id": "b", "pred": "supports"}])  # missing c
        rep = ba.align(ba.load_gold(gold), {"p1": ba.load_preds(p1), "p2": ba.load_preds(p2)})
        self.assertEqual(rep["n"], 2)                 # paired denominator = intersection
        self.assertEqual(rep["n_gold"], 3)
        self.assertFalse(rep["coverage_ok"])
        self.assertEqual(rep["coverage"]["p2"]["missing"], 1)
        # full-denominator acc: missing gold row counts as WRONG (not excluded)
        # p1: a ok, b wrong, c ok -> 2/3 ; p2: a ok, b wrong, c missing(wrong) -> 1/3
        self.assertAlmostEqual(rep["metrics_full"]["p1"], 0.6667, places=3)
        self.assertAlmostEqual(rep["metrics_full"]["p2"], 0.3333, places=3)
        self.assertTrue(rep["warnings"])

    def test_identical_full_coverage_ok(self):
        gold = dump([{"id": str(i), "relation": "supports"} for i in range(5)])
        a = dump([{"id": str(i), "pred": "supports"} for i in range(5)])
        b = dump([{"id": str(i), "pred": "refutes"} for i in range(5)])
        rep = ba.align(ba.load_gold(gold), {"A": ba.load_preds(a), "B": ba.load_preds(b)})
        self.assertTrue(rep["coverage_ok"])
        self.assertEqual(rep["warnings"], [])
        self.assertEqual(rep["metrics_full"]["A"], 1.0)
        self.assertEqual(rep["metrics_full"]["B"], 0.0)
        self.assertEqual(rep["metrics"]["A"], rep["metrics_full"]["A"])  # full coverage -> equal

    def test_duplicate_ids_rejected(self):
        p = dump([{"id": "a", "pred": "supports"}, {"id": "a", "pred": "refutes"}])
        with self.assertRaises(ValueError):
            ba.load_preds(p)

    def test_strict_exit_on_coverage_mismatch(self):
        gold = dump([{"id": "a", "relation": "supports"}, {"id": "b", "relation": "supports"}])
        p1 = dump([{"id": "a", "pred": "supports"}, {"id": "b", "pred": "supports"}])
        p2 = dump([{"id": "a", "pred": "supports"}])  # missing b
        rc = ba.main(["--gold", gold, "--branch", "p1=" + p1, "--branch", "p2=" + p2, "--strict"])
        self.assertEqual(rc, 1)
        rc_ok = ba.main(["--gold", gold, "--branch", "p1=" + p1])
        self.assertEqual(rc_ok, 0)


if __name__ == "__main__":
    unittest.main()
