"""calib_check: one-pass calibration/selective diagnostic that must only 'ship' when a real band exists."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import calib_check as cc  # noqa: E402

YUE_TEST = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")


def _rows(n, conf, gold, pred):
    out = []
    for i in range(n):
        rest = (1.0 - conf) / 2
        probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
                 "insufficient": [rest, rest, conf]}[pred]
        out.append({"id": str(i), "gold": gold, "order": ["supports", "refutes", "insufficient"], "probs": probs})
    return out


class CalibCheckTest(unittest.TestCase):
    def test_ship_when_confident_and_correct_band_exists(self):
        rep = cc.evaluate(_rows(50, 0.95, "supports", "supports"), min_acc=0.90, min_coverage=0.2)
        self.assertTrue(rep["ship"])
        self.assertIsNotNone(rep["chosen"])
        self.assertGreaterEqual(rep["chosen"]["auto_acc"], 0.90)

    def test_do_not_ship_when_all_wrong(self):
        rep = cc.evaluate(_rows(50, 0.95, "refutes", "supports"), min_acc=0.90, min_coverage=0.2)
        self.assertFalse(rep["ship"])
        self.assertIn("DO NOT ship", rep["verdict"])

    def test_do_not_ship_when_coverage_rule_unreachable(self):
        # perfect but only reachable in a tiny band -> min_coverage 0.99 only satisfied if all items confident;
        # use a mix so the confident band is small
        rows = _rows(10, 0.95, "supports", "supports") + _rows(90, 0.40, "supports", "supports")
        rep = cc.evaluate(rows, min_acc=0.90, min_coverage=0.5)
        self.assertFalse(rep["ship"])

    def test_bad_row_raises(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "bad.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "0", "gold": "supports"}) + "\n")
            with self.assertRaises(ValueError):
                cc._load(p)

    def test_cli_writes_report_on_real_fixture(self):
        if not os.path.exists(YUE_TEST):
            self.skipTest("fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "cc.json")
            rc = cc.main(["--probs", YUE_TEST, "--out", out])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertEqual(d["n"], 360)
            self.assertIn("ship", d)
            self.assertGreaterEqual(d["aurc"], 0.0)
            self.assertLessEqual(d["aurc"], 1.0)


if __name__ == "__main__":
    unittest.main()
