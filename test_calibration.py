"""Calibration report tests. Run: python -m unittest test_calibration."""
import unittest

import yuejian_eval as y


def fixtures():
    samples = {
        "a": {"lang": "zh", "answer": "x", "evidence": [], "reference": {"relation": "supports"}},
        "b": {"lang": "yue", "answer": "y", "evidence": [], "reference": {"relation": "refutes"}},
        "c": {"lang": "en", "answer": "z", "evidence": [], "reference": {"relation": "insufficient"}},
    }
    preds = {
        "a": {"status": "completed", "relation": "supports", "scores": [0.9, 0.05, 0.05]},
        "b": {"status": "completed", "relation": "refutes", "scores": [0.1, 0.8, 0.1]},
        "c": {"status": "completed", "relation": "insufficient", "scores": [0.05, 0.05, 0.9]},
    }
    return samples, preds


class CalibrationTests(unittest.TestCase):
    def test_basic(self):
        samples, preds = fixtures()
        cal = y.calibration(preds, samples)
        self.assertEqual(cal["n"], 3)
        self.assertEqual(cal["accuracy"], 1.0)
        self.assertGreaterEqual(cal["ece"], 0.0)
        self.assertLessEqual(cal["ece"], 1.0)
        self.assertIn("0.5", cal["selective_by_confidence"])

    def test_none_without_scores(self):
        samples, preds = fixtures()
        for out in preds.values():
            out.pop("scores")
        self.assertIsNone(y.calibration(preds, samples))


if __name__ == "__main__":
    unittest.main()
