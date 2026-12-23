"""lang_calib: fit a threshold on one language and judge it on the holdout - the rule must be declared first."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import lang_calib as lc  # noqa: E402

YUE_DEV = os.path.join(HERE, "examples", "canto_legal", "canto_dev100_probs.jsonl")
YUE_TEST = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")


def _rows(n, conf, gold, pred, label_pool=("supports", "refutes", "insufficient")):
    """Make n rows whose top-1 is `pred` with probability `conf`, gold `gold`."""
    out = []
    for i in range(n):
        rest = (1.0 - conf) / 2
        probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
                 "insufficient": [rest, rest, conf]}[pred]
        out.append({"id": str(i), "gold": gold, "order": list(label_pool), "probs": probs})
    return out


class BandTest(unittest.TestCase):
    def test_band_counts_only_confident_rows(self):
        rows = _rows(10, 0.8, "supports", "supports") + _rows(10, 0.6, "supports", "supports")
        b = lc.band(rows, 0.75)
        self.assertEqual(b["auto_n"], 10)
        self.assertEqual(b["coverage"], 0.5)
        self.assertEqual(b["auto_acc"], 1.0)

    def test_band_accuracy_drops_when_prediction_is_wrong(self):
        rows = _rows(4, 0.95, "refutes", "supports") + _rows(4, 0.95, "supports", "supports")
        b = lc.band(rows, 0.90)
        self.assertEqual(b["auto_n"], 8)
        self.assertEqual(b["auto_acc"], 0.5)

    def test_empty_band_is_none_not_zero(self):
        b = lc.band(_rows(5, 0.5, "supports", "supports"), 0.99)
        self.assertEqual(b["auto_n"], 0)
        self.assertIsNone(b["auto_acc"])


class RuleTest(unittest.TestCase):
    def test_rule_must_be_satisfiable_on_dev_or_reported_unsatisfiable(self):
        # dev has no confident-correct rows -> chosen must be None and verdict must say so
        dev = _rows(30, 0.6, "supports", "refutes")
        test = _rows(30, 0.6, "supports", "refutes")
        rep = lc.run(dev, test, min_acc=0.90, min_n=10, fit_temp=False)
        self.assertIsNone(rep["chosen"])
        self.assertFalse(rep["holds"])
        self.assertIn("no reliable high-confidence band", rep["verdict"])

    def test_chosen_threshold_is_reported_against_holdout(self):
        dev = _rows(20, 0.95, "supports", "supports")
        test = _rows(20, 0.95, "supports", "supports")
        rep = lc.run(dev, test, min_acc=0.90, min_n=10, taus=[0.9], fit_temp=False)
        self.assertIsNotNone(rep["chosen"])
        self.assertEqual(rep["holdout_at_chosen"]["auto_acc"], 1.0)
        self.assertTrue(rep["holds"])

    def test_holdout_can_contradict_dev(self):
        dev = _rows(20, 0.95, "supports", "supports")
        test = _rows(20, 0.95, "refutes", "supports")   # confident but wrong on holdout
        rep = lc.run(dev, test, min_acc=0.90, min_n=10, taus=[0.9], fit_temp=False)
        self.assertIsNotNone(rep["chosen"])
        self.assertFalse(rep["holds"])
        self.assertIn("does NOT hold", rep["verdict"])


class RealCantoneseTest(unittest.TestCase):
    def test_cantonese_has_no_90pct_band_in_this_model(self):
        if not (os.path.exists(YUE_DEV) and os.path.exists(YUE_TEST)):
            self.skipTest("cantonese fixtures not shipped")
        rep = lc.run(lc._load(YUE_DEV), lc._load(YUE_TEST), min_acc=0.90, min_n=10)
        self.assertIsNone(rep["chosen"])                  # measured, not aspirational
        self.assertLessEqual(rep["dev_best_available"]["auto_acc"], 0.90)
        self.assertGreaterEqual(rep["holdout_at_dev_best"]["auto_n"], 20)


class RiskCoverageTest(unittest.TestCase):
    def test_perfect_model_aurc_zero(self):
        rows = _rows(20, 0.9, "supports", "supports")  # every top-1 correct
        rc = lc.risk_coverage(rows)
        self.assertEqual(rc["aurc"], 0.0)
        self.assertEqual(rc["base_acc"], 1.0)
        self.assertEqual(rc["curve"][-1]["coverage"], 1.0)

    def test_all_wrong_aurc_one(self):
        rows = _rows(20, 0.9, "refutes", "supports")  # every top-1 wrong
        rc = lc.risk_coverage(rows)
        self.assertEqual(rc["aurc"], 1.0)

    def test_confident_correct_first_beats_confident_wrong_first(self):
        good = _rows(10, 0.9, "supports", "supports") + _rows(10, 0.55, "refutes", "supports")
        bad = _rows(10, 0.9, "refutes", "supports") + _rows(10, 0.55, "supports", "supports")
        self.assertLess(lc.risk_coverage(good)["aurc"], lc.risk_coverage(bad)["aurc"])

    def test_empty_is_none(self):
        self.assertIsNone(lc.risk_coverage([]))


class TemperatureCvTest(unittest.TestCase):
    def test_overconfident_ece_drops(self):
        rows = _rows(50, 0.9, "supports", "supports") + _rows(50, 0.9, "refutes", "supports")
        rep = lc.temperature_cv(rows, folds=5)
        self.assertEqual(rep["folds"], 5)
        self.assertEqual(len(rep["temps"]), 5)
        self.assertLess(rep["ece_after"], rep["ece_before"])           # calibration improves
        self.assertLessEqual(0.0, rep["aurc_after"])                   # ranking may move; keep it a real number
        self.assertLessEqual(rep["aurc_after"], 1.0)

    def test_perfect_model_aurc_zero(self):
        rows = _rows(40, 0.7, "supports", "supports")
        rep = lc.temperature_cv(rows, folds=4)
        self.assertEqual(rep["aurc_before"], 0.0)
        self.assertEqual(rep["aurc_after"], 0.0)

    def test_empty_is_none(self):
        self.assertIsNone(lc.temperature_cv([]))


class CliTest(unittest.TestCase):
    def test_cli_writes_report(self):
        if not os.path.exists(YUE_DEV):
            self.skipTest("fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "calib.json")
            rc = lc.main(["--dev", YUE_DEV, "--test", YUE_TEST, "--out", out, "--no-temp"])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertEqual(d["dev_n"], 100)
            self.assertEqual(d["test_n"], 360)


if __name__ == "__main__":
    unittest.main()
