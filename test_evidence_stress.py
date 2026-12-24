"""Tests for tools/evidence_stress.py (the evidence pressure-test capability from I05/I09).

What matters here (all ML-free):
- select() really returns the evidence with the highest claim-evidence bigram Jaccard (the I09 fix);
- build_multi(K) yields exactly K evidences, keeps the originals, and is deterministic per seed;
- run() produces a monotone-usable {K: acc} curve on a stub scorer, and selecting the top evidence
  is never worse than using all evidences for the lexical stub (the mechanism direction from I09).
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import evidence_stress as es  # noqa: E402


ROWS = [
    {"id": "a", "answer": "永康街是台北的美食街", "evidence": [{"id": "e0", "text": "永康街是台北的美食街"}],
     "reference": {"relation": "supports"}},
    {"id": "b", "answer": "他在1819年出生", "evidence": [{"id": "e0", "text": "他在1817年出生"}],
     "reference": {"relation": "refutes"}},
    {"id": "c", "answer": "某個說法", "evidence": [{"id": "e0", "text": "某條證據"}],
     "reference": {"relation": "insufficient"}},
]


class TestEvidenceStress(unittest.TestCase):
    def test_select_picks_highest_overlap(self):
        claim = "永康街是台北的美食街"
        evs = [{"id": "x", "text": "完全無關的內容"}, {"id": "y", "text": "永康街是台北的美食街"},
               {"id": "z", "text": "另一段無關文字"}]
        picked = es.select(claim, evs, topk=1)
        self.assertEqual(len(picked), 1)
        self.assertEqual(picked[0]["id"], "y")

    def test_build_multi_keeps_size_and_deterministic(self):
        rows = ROWS + [{"id": "d%d" % i, "answer": "聲明%d" % i,
                        "evidence": [{"id": "e0", "text": "獨特證據內容編號%d" % i}],
                        "reference": {"relation": "insufficient"}} for i in range(6)]
        m1 = es.build_multi(rows, K=6, seed=17)
        m2 = es.build_multi(rows, K=6, seed=17)
        self.assertEqual([e["text"] for e in m1[0]["evidence"]], [e["text"] for e in m2[0]["evidence"]])
        for r in m1:
            self.assertEqual(len(r["evidence"]), 6)
            self.assertIn("e0", {e["id"] for e in r["evidence"]})  # original kept

    def test_stub_curve_and_select_not_worse(self):
        base = es.run(ROWS, es.stub_scorer(), [1, 2, 6], use_select=False, seed=17)
        sel = es.run(ROWS, es.stub_scorer(), [1, 2, 6], use_select=True, seed=17)
        self.assertEqual(set(base), {1, 2, 6})
        for K in (1, 2, 6):
            self.assertIsNotNone(base[K])
            self.assertGreaterEqual(sel[K], base[K])  # I09 mechanism direction: select >= base


if __name__ == "__main__":
    unittest.main()
