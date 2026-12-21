import unittest

from local_backend import soft_band


class SoftBandTest(unittest.TestCase):
    def test_strong_bands(self):
        self.assertEqual(soft_band([0.9, 0.05, 0.05]), "supports")
        self.assertEqual(soft_band([0.05, 0.9, 0.05]), "refutes")
        self.assertEqual(soft_band([0.05, 0.05, 0.9]), "insufficient")

    def test_partial_and_abstain(self):
        self.assertEqual(soft_band([0.5, 0.3, 0.2]), "partially_supported")
        self.assertEqual(soft_band([0.4, 0.35, 0.25]), "partially_supported")
        self.assertEqual(soft_band([0.2, 0.4, 0.4]), "abstain")

    def test_thresholds_configurable(self):
        self.assertEqual(soft_band([0.6, 0.2, 0.2], hi=0.55), "supports")
        self.assertEqual(soft_band([0.25, 0.2, 0.2], lo=0.2, hi=0.7), "partially_supported")

    def test_weak_refutes_symmetric(self):
        # off by default -> abstain; on -> partially_refutes
        self.assertEqual(soft_band([0.25, 0.55, 0.20]), "abstain")
        self.assertEqual(soft_band([0.25, 0.55, 0.20], weak_refutes=True), "partially_refutes")
        # support-leaning still wins the support band
        self.assertEqual(soft_band([0.55, 0.25, 0.20], weak_refutes=True), "partially_supported")


if __name__ == "__main__":
    unittest.main()
