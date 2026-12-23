# -*- coding: utf-8 -*-
"""Tests for stratified_eval categorical-field stratification (cross-language / cross-scenario)."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from tools import stratified_eval as se  # noqa: E402


def _probs(rows):
    return [{"id": i, "order": ["supports", "refutes", "insufficient"], "probs": [pp, 0.2, 0.1]}
            for i, pp in rows]


class CategoricalStratifyTest(unittest.TestCase):
    def test_by_lang_field(self):
        data = [
            {"id": "a", "lang": "zh", "evidence": "x"},
            {"id": "b", "lang": "zh", "evidence": "x"},
            {"id": "c", "lang": "yue", "evidence": "x"},
        ]
        probs = [
            {"id": "a", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
            {"id": "b", "gold": "refutes", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
            {"id": "c", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
        ]
        rep = se.evaluate(probs, data, by="lang", mode="argmax")
        self.assertEqual(rep["by"], "lang")
        self.assertEqual(set(rep["strata"]), {"zh", "yue"})
        self.assertEqual(rep["strata"]["zh"]["n"], 2)
        self.assertEqual(rep["strata"]["zh"]["accuracy"], 0.5)  # a ok, b wrong
        self.assertEqual(rep["strata"]["yue"]["n"], 1)
        self.assertEqual(rep["strata"]["yue"]["accuracy"], 1.0)

    def test_missing_field_skipped_and_min_n(self):
        data = [{"id": "a", "domain": "人物"}, {"id": "b"}, {"id": "c", "domain": "人物"}]
        probs = [
            {"id": "a", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
            {"id": "b", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
            {"id": "c", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
        ]
        rep = se.evaluate(probs, data, by="domain")
        self.assertEqual(set(rep["strata"]), {"人物"})  # row b has no domain -> skipped
        rep2 = se.evaluate(probs, data, by="domain", min_n=5)
        self.assertEqual(rep2["strata"], {})  # 人物 has n=2 < 5

    def test_numeric_still_works(self):
        data = [{"id": "a", "evidence": "短"}, {"id": "b", "evidence": "很长的证据" * 40}]
        probs = [
            {"id": "a", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
            {"id": "b", "gold": "supports", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
        ]
        rep = se.evaluate(probs, data, by="len")
        self.assertEqual(rep["by"], "len")
        # both under/over buckets present with numeric string keys
        for k in rep["strata"]:
            self.assertRegex(k, r"^\d")


if __name__ == "__main__":
    unittest.main()
