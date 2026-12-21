"""Unit tests for the pairwise two-stage adapter helpers (no torch/transformers needed)."""
import unittest

from local_backend import combine_pairwise_scores, pairwise_relation


class TestPairwiseHelpers(unittest.TestCase):
    def test_combine_order_and_mass(self):
        # order [supports, refutes, insufficient]
        s = combine_pairwise_scores(0.2, 0.7, 0.3)
        self.assertAlmostEqual(s[0], 0.8 * 0.7, places=6)
        self.assertAlmostEqual(s[1], 0.8 * 0.3, places=6)
        self.assertAlmostEqual(s[2], 0.2, places=6)
        self.assertAlmostEqual(sum(s), 1.0, places=6)

    def test_combine_pure_insufficient(self):
        s = combine_pairwise_scores(1.0, 0.5, 0.5)
        self.assertEqual(s[2], 1.0)
        self.assertEqual(s[0], 0.0)
        self.assertEqual(s[1], 0.0)

    def test_relation_threshold_routes_insufficient(self):
        self.assertEqual(pairwise_relation(0.6, 0.9, 0.1, threshold=0.5), "insufficient")
        self.assertEqual(pairwise_relation(0.5, 0.9, 0.1, threshold=0.5), "insufficient")

    def test_relation_with_evidence_sup_ref(self):
        self.assertEqual(pairwise_relation(0.1, 0.8, 0.2, threshold=0.5), "supports")
        self.assertEqual(pairwise_relation(0.1, 0.3, 0.7, threshold=0.5), "refutes")

    def test_relation_custom_threshold(self):
        self.assertEqual(pairwise_relation(0.45, 0.8, 0.2, threshold=0.4), "insufficient")
        self.assertEqual(pairwise_relation(0.35, 0.8, 0.2, threshold=0.4), "supports")


if __name__ == "__main__":
    unittest.main()
