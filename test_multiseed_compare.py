"""Tests for tools/multiseed_compare.py (probability-based; no torch)."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import multiseed_compare as msc  # noqa: E402

ORDER = ["supports", "refutes", "insufficient"]
GOLDS = ["supports", "refutes", "insufficient"]


def _write(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def _probs(pred):
    return [0.9 if l == pred else 0.05 for l in ORDER]


def _mk(tmp, name, n=40, wrong=0):
    rows = []
    for i in range(n):
        g = GOLDS[i % 3]
        p = g
        if i < wrong:                      # first `wrong` items mispredicted
            p = GOLDS[(i + 1) % 3]
        rows.append({"id": "x%d" % i, "gold": g, "order": ORDER, "probs": _probs(p)})
    path = os.path.join(tmp, name + ".jsonl")
    _write(path, rows)
    return path


class MultiSeedCompareTest(unittest.TestCase):
    def test_table_and_pairs(self):
        tmp = tempfile.mkdtemp(prefix="msc_")
        A = _mk(tmp, "A", n=40, wrong=0)
        B = _mk(tmp, "B", n=40, wrong=10)   # 30/40 correct
        C = _mk(tmp, "C", n=40, wrong=0)    # identical to A
        res = msc.run({"A": A, "B": B, "C": C})
        self.assertEqual(res["n_models"], 3)
        self.assertAlmostEqual(res["models"]["A"]["acc"], 1.0, places=4)
        self.assertAlmostEqual(res["models"]["B"]["acc"], 0.75, places=4)
        ab = res["pairs"]["A_vs_B"]
        self.assertEqual(ab["n"], 40)
        self.assertEqual(ab["diff_pp"], 25.0)
        self.assertLess(ab["mcnemar"]["p"], 0.05)
        self.assertIn("detectable", ab["conclusion"])
        ac = res["pairs"]["A_vs_C"]
        self.assertEqual(ac["diff_pp"], 0.0)
        self.assertIn("inconclusive", ac["conclusion"])
        self.assertIn("MDE_pp", ab)

    def test_inconclusive_when_below_mde(self):
        tmp = tempfile.mkdtemp(prefix="msc2_")
        A = _mk(tmp, "A", n=60, wrong=0)
        B = _mk(tmp, "B", n=60, wrong=1)    # diff 1/60=1.67pp, tiny -> likely below MDE
        res = msc.run({"A": A, "B": B})
        ab = res["pairs"]["A_vs_B"]
        self.assertIn("inconclusive", ab["conclusion"])

    def test_requires_two_models(self):
        tmp = tempfile.mkdtemp(prefix="msc3_")
        A = _mk(tmp, "A", n=6)
        with self.assertRaises(SystemExit):
            msc.main(["--model", "A=" + A])


if __name__ == "__main__":
    unittest.main()
