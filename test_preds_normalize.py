# -*- coding: utf-8 -*-
"""Tests for preds_normalize (model-output adapter) and version_regression probs interop."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from tools.preds_normalize import decode_row, normalize  # noqa: E402
from tools import version_regression as vr  # noqa: E402

CANTO = os.path.join(HERE, "examples", "canto_legal")


class DecodeRowTest(unittest.TestCase):
    def test_probs_argmax(self):
        r = {"id": "a", "gold": "supports", "order": ["supports", "refutes", "insufficient"],
             "probs": [0.7, 0.2, 0.1]}
        d = decode_row(r)
        self.assertEqual(d["predicted"], "supports")
        self.assertEqual(d["gold"], "supports")
        self.assertAlmostEqual(d["conf"], 0.7, places=6)
        self.assertAlmostEqual(d["margin"], 0.5, places=6)

    def test_binary_mode(self):
        # insufficient probability dropped, supports vs refutes renormalised
        r = {"id": "b", "gold": "refutes", "order": ["supports", "refutes", "insufficient"],
             "probs": [0.3, 0.4, 0.3]}
        self.assertEqual(decode_row(r, mode="argmax")["predicted"], "refutes")
        r2 = {"id": "c", "order": ["supports", "refutes", "insufficient"], "probs": [0.2, 0.2, 0.6]}
        d = decode_row(r2, mode="binary")  # 0.2 vs 0.2 -> tie broken by stable order? both equal
        self.assertIn(d["predicted"], ("supports", "refutes"))
        self.assertNotEqual(d["predicted"], "insufficient")

    def test_abstain_threshold(self):
        r = {"id": "d", "order": ["supports", "refutes", "insufficient"], "probs": [0.5, 0.45, 0.05]}
        self.assertEqual(decode_row(r, mode="abstain", conf_min=0.9, margin_min=0.5)["predicted"], "abstain")
        r2 = {"id": "e", "order": ["supports", "refutes", "insufficient"], "probs": [0.95, 0.03, 0.02]}
        self.assertEqual(decode_row(r2, mode="abstain", conf_min=0.9, margin_min=0.5)["predicted"], "supports")

    def test_plain_label_and_predicted(self):
        self.assertEqual(decode_row({"id": "f", "relation": "refutes", "gold": "refutes"})["predicted"], "refutes")
        self.assertEqual(decode_row({"id": "g", "label": "supports"})["predicted"], "supports")
        self.assertEqual(decode_row({"id": "h", "predicted": "insufficient", "gold": "insufficient"})["predicted"], "insufficient")


class RealDataInteropTest(unittest.TestCase):
    """The adapter must reproduce the r232 hand-computed numbers on the real Cantonese probs,
    proving raw model probability dumps can feed version_regression directly (口径一致)."""

    def _load(self, name):
        with open(os.path.join(CANTO, name), encoding="utf-8") as fh:
            return [json.loads(l) for l in fh if l.strip()]

    def test_version_regression_accepts_probs_dump(self):
        base_p = os.path.join(CANTO, "canto_test360_probs.jsonl")
        new_p = os.path.join(CANTO, "canto_test360_g34arm_probs.jsonl")
        rep = vr.compare(vr.load(base_p), vr.load(new_p))
        self.assertEqual(rep["n"], 360)
        self.assertAlmostEqual(rep["base_acc"], 0.6806, places=3)
        self.assertAlmostEqual(rep["new_acc"], 0.8583, places=3)
        t = rep["transitions"]
        self.assertEqual((t["kept"], t["fixed"], t["regressed"], t["persistent"]), (235, 74, 10, 41))

    def test_normalize_matches_direct_decode(self):
        rows = self._load("canto_test360_probs.jsonl")
        out = normalize(rows)
        correct = sum(1 for r, src in zip(out, rows) if r["predicted"] == r["gold"])
        self.assertEqual(round(correct / len(out), 4), 0.6806)


if __name__ == "__main__":
    unittest.main()
