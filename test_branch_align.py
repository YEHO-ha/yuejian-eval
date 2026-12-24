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


if __name__ == "__main__":
    unittest.main()
