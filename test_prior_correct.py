import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import prior_adjust as pa  # noqa: E402

ORDER = ("supports", "refutes", "insufficient")
PRI = {"supports": 0.333, "refutes": 0.231, "insufficient": 0.435}


class PriorCorrectTest(unittest.TestCase):
    def test_tau0_is_argmax(self):
        self.assertEqual(pa.adjust_all(ORDER, [0.40, 0.30, 0.30], PRI, 0.0), "supports")

    def test_tau1_penalises_overrepresented_class(self):
        # insufficient p=.45 but prior is high (.435) -> dividing by prior lifts supports .40/.333
        self.assertEqual(pa.adjust_all(ORDER, [0.40, 0.15, 0.45], PRI, 1.0), "supports")

    def test_missing_prior_raises(self):
        with self.assertRaises(ValueError):
            pa.adjust_all(ORDER, [0.4, 0.3, 0.3], {"supports": 0.5}, 1.0)

    def test_metrics_accuracy(self):
        preds = {"a": "supports", "b": "refutes"}
        gold = {"a": "supports", "b": "supports"}
        m = pa.metrics(preds, gold)
        self.assertAlmostEqual(m["accuracy"], 0.5, places=6)


if __name__ == "__main__":
    unittest.main()
