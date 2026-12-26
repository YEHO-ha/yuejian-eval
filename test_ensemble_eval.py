"""Tests for tools/ensemble_eval.py.

What matters: an ensemble of identical members must equal the member; an ensemble of complementary
members must beat the member mean (the r523 point: seed ensembling up); macro-F1 / per-class recall
must be right; ids without consistent gold are dropped; misaligned label order must be refused (not
silently aligned by position); and the optional binary view groups labels correctly.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import ensemble_eval as ee  # noqa: E402

ORDER = ["supports", "refutes", "insufficient"]


def dump(rows, name="p.jsonl"):
    d = tempfile.mkdtemp()
    path = os.path.join(d, name)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


def row(i, gold, probs, order=None):
    return {"id": i, "order": order or ORDER, "probs": probs, "gold": gold}


class EnsembleEvalTest(unittest.TestCase):
    def test_identical_members_ensemble_equals_member(self):
        rows = [
            row("a", "supports", [0.9, 0.05, 0.05]),
            row("b", "refutes", [0.1, 0.8, 0.1]),
            row("c", "insufficient", [0.1, 0.1, 0.8]),
        ]
        p = dump(rows)
        res = ee.evaluate([("m1", p), ("m2", p)])
        m = res["members"]["m1"]
        self.assertAlmostEqual(res["ensemble"]["acc"], m["acc"])
        self.assertAlmostEqual(res["ensemble"]["macro_f1"], m["macro_f1"])
        self.assertAlmostEqual(res["ensemble"]["acc"], 1.0)
        self.assertAlmostEqual(res["ensemble_minus_member_mean"]["acc"], 0.0)

    def test_ensemble_beats_member_mean(self):
        A = [
            row("0", "supports", [0.9, 0.05, 0.05]),
            row("1", "refutes", [0.1, 0.8, 0.1]),
            row("2", "insufficient", [0.7, 0.2, 0.1]),   # A wrong
            row("3", "supports", [0.1, 0.1, 0.8]),        # A wrong
        ]
        B = [
            row("0", "supports", [0.1, 0.8, 0.1]),        # B wrong
            row("1", "refutes", [0.7, 0.2, 0.1]),         # B wrong
            row("2", "insufficient", [0.1, 0.1, 0.8]),
            row("3", "supports", [0.9, 0.05, 0.05]),
        ]
        pa, pb = dump(A, "a.jsonl"), dump(B, "b.jsonl")
        res = ee.evaluate([("A", pa), ("B", pb)])
        self.assertAlmostEqual(res["members"]["A"]["acc"], 0.5)
        self.assertAlmostEqual(res["members"]["B"]["acc"], 0.5)
        self.assertAlmostEqual(res["member_mean"]["acc"], 0.5)
        self.assertAlmostEqual(res["ensemble"]["acc"], 1.0)
        self.assertGreater(res["ensemble_minus_member_mean"]["acc"], 0.4)

    def test_macro_f1_and_recall(self):
        items = [("supports", "supports"), ("refutes", "supports"), ("insufficient", "supports")]
        acc, mf1, per = ee._metrics(items, ORDER)
        self.assertAlmostEqual(acc, 1.0 / 3.0)
        self.assertAlmostEqual(per["supports"]["recall"], 1.0)
        self.assertAlmostEqual(per["supports"]["precision"], 1.0 / 3.0)
        self.assertAlmostEqual(per["refutes"]["recall"], 0.0)
        self.assertAlmostEqual(mf1, (0.5 + 0.0 + 0.0) / 3.0)

    def test_id_intersection_and_gold_filter(self):
        A = [row("x", "supports", [0.9, 0.05, 0.05]),
             row("y", "refutes", [0.1, 0.8, 0.1])]
        # B misses x, has y and an extra z (gold None), plus a conflicting y? keep consistent
        B = [row("y", "refutes", [0.1, 0.8, 0.1]),
             row("z", "supports", [0.9, 0.05, 0.05])]
        pa, pb = dump(A, "a.jsonl"), dump(B, "b.jsonl")
        res = ee.evaluate([("A", pa), ("B", pb)])
        self.assertEqual(res["n"], 1)  # only y is common
        # id with gold None is dropped
        C = [row("w", "supports", [0.9, 0.05, 0.05])]
        D = [row("w", None, [0.9, 0.05, 0.05])]
        # gold differs (supports vs None) so id dropped; nothing left -> raises
        self.assertRaises(ValueError, ee.evaluate,
                          [("C", dump(C, "c2.jsonl")), ("D", dump(D, "d2.jsonl"))])

    def test_order_mismatch_raises(self):
        A = [row("a", "supports", [0.9, 0.05, 0.05], order=["supports", "refutes", "insufficient"])]
        B = [row("a", "supports", [0.9, 0.05, 0.05], order=["supports", "insufficient", "refutes"])]
        pa, pb = dump(A, "a.jsonl"), dump(B, "b.jsonl")
        self.assertRaises(ValueError, ee.evaluate, [("A", pa), ("B", pb)])

    def test_binary_mode(self):
        rows = [
            row("a", "supports", [0.8, 0.1, 0.1]),
            row("b", "refutes", [0.1, 0.8, 0.1]),
            row("c", "insufficient", [0.1, 0.1, 0.8]),
        ]
        p = dump(rows)
        res = ee.evaluate([("m", p)], mode="binary", binary_positive=["supports", "refutes"])
        self.assertIn("binary", res)
        self.assertAlmostEqual(res["binary"]["acc"], 1.0)

    def test_probs_length_mismatch_raises(self):
        bad = [{"id": "a", "order": ORDER, "probs": [0.9, 0.1], "gold": "supports"}]
        self.assertRaises(ValueError, ee.load, dump(bad))


if __name__ == "__main__":
    unittest.main()
