"""A6 stress-pair tests. Run: python -m unittest test_stress_pairs."""
import json
import unittest
from collections import Counter
from pathlib import Path

import yuejian_eval as y


class StressPairs(unittest.TestCase):
    def setUp(self):
        self.s = y.load("data/examples.jsonl")
        self.edits = json.loads(Path("data/edits.json").read_text(encoding="utf-8"))
        self.pairs = y.build_stress_pairs(self.s, manual_edits=self.edits)

    def test_min_pairs_and_coverage(self):
        self.assertGreaterEqual(len(self.pairs), 30)
        self.assertEqual({p["lang"] for p in self.pairs}, {"zh", "yue", "en"})
        kinds = Counter(p["kind"] for p in self.pairs)
        for kind in ("remove", "distractor"):
            self.assertGreaterEqual(kinds[kind], 5)
        for pair in self.pairs:
            self.assertEqual(pair["expected_relation"], y.STRESS_EXPECTED[pair["kind"]])

    def test_probe_hides_reference(self):
        for pair in self.pairs:
            self.assertNotIn("reference", pair)

    def test_evaluate_counts_insufficient(self):
        class AlwaysIns:
            def predict(self, sample):
                return {"status": "completed", "relation": "insufficient",
                        "evidence_ids": [], "spans": []}
        r = y.evaluate_stress(self.pairs, AlwaysIns())
        expected = sum(1 for p in self.pairs if p["expected_relation"] == "insufficient")
        self.assertEqual(r["pairs"], len(self.pairs))
        self.assertEqual(r["stress_correct"], expected)
        self.assertIn("hold_acc", r)
        for kind in y.STRESS_KINDS:
            if any(p["kind"] == kind for p in self.pairs):
                self.assertIn(kind, r["by_kind"])


if __name__ == "__main__":
    unittest.main()
