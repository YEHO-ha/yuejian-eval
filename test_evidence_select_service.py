"""Tests for the service-entry evidence-select front end (real_backend_check.reduce_evidence, I09 fix).

ML-free: verifies that when a sample carries multiple evidence passages, reduce_evidence keeps the one
most overlapping the claim (bigram Jaccard), and is a no-op for a single-evidence sample.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import real_backend_check as rbc  # noqa: E402


class TestServiceEvidenceSelect(unittest.TestCase):
    def test_picks_top_overlap(self):
        s = {"answer": "永康街是台北美食街",
             "evidence": [{"id": "x", "text": "完全無關內容"}, {"id": "y", "text": "永康街是台北美食街"},
                          {"id": "z", "text": "另一段無關"}]}
        out = rbc.reduce_evidence(s, topk=1)
        self.assertEqual(len(out["evidence"]), 1)
        self.assertEqual(out["evidence"][0]["id"], "y")
        self.assertEqual(len(s["evidence"]), 3)  # original not mutated

    def test_noop_when_single(self):
        s = {"answer": "a", "evidence": [{"id": "e0", "text": "b"}]}
        self.assertIs(rbc.reduce_evidence(s, topk=1), s)


if __name__ == "__main__":
    unittest.main()
