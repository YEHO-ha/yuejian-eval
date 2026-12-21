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

    def test_selective_policy(self):
        samples, preds = fixtures()
        sp = y.selective_policy(preds, samples, thresholds=(0.5, 0.85))
        self.assertEqual(sp["n"], 3)
        self.assertAlmostEqual(sp["by_threshold"]["0.5"]["coverage"], 1.0)
        self.assertEqual(sp["by_threshold"]["0.5"]["auto_accuracy"], 1.0)
        # confidences .9/.8/.9: at t=0.85 only the two .9 rows are covered
        self.assertAlmostEqual(sp["by_threshold"]["0.85"]["coverage"], round(2 / 3, 4))

    def test_ensemble_predictions(self):
        a = {"x": {"status": "completed", "relation": "supports", "scores": [0.6, 0.3, 0.1]}}
        b = {"x": {"status": "completed", "relation": "refutes", "scores": [0.2, 0.7, 0.1]}}
        out = y.ensemble_predictions(a, b, ("supports", "refutes", "insufficient"))
        self.assertAlmostEqual(out["x"]["scores"][0], 0.4)
        self.assertAlmostEqual(out["x"]["scores"][1], 0.5)
        self.assertEqual(out["x"]["relation"], "refutes")

    def test_ensemble_backend(self):
        class _S:
            def __init__(self, rel, scores):
                self.rel, self.scores = rel, scores

            def predict(self, fields):
                return {"status": "completed", "relation": self.rel, "scores": self.scores}

        eb = y._EnsembleBackend(_S("supports", [0.6, 0.3, 0.1]),
                                _S("refutes", [0.2, 0.7, 0.1]),
                                ("supports", "refutes", "insufficient"))
        out = eb.predict({})
        self.assertEqual(out["relation"], "refutes")
        self.assertAlmostEqual(out["scores"][0], 0.4)


if __name__ == "__main__":
    unittest.main()
