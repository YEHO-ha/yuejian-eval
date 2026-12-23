"""threshold_transfer: within/cross dataset confidence-threshold stability."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import threshold_transfer as tt  # noqa: E402

CANTO = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")


def _rows(n, conf, gold, pred):
    out = []
    for i in range(n):
        rest = (1.0 - conf) / 2
        probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
                 "insufficient": [rest, rest, conf]}[pred]
        out.append({"id": str(i), "gold": gold, "order": ["supports", "refutes", "insufficient"], "probs": probs})
    return out


class ThresholdTransferTest(unittest.TestCase):
    def test_fit_tau_none_when_unreachable(self):
        rows = _rows(40, 0.95, "refutes", "supports")  # all wrong -> no band meets accuracy
        self.assertIsNone(tt.fit_tau(rows, min_acc=0.90, min_coverage=0.2, min_n=5))

    def test_fit_tau_picks_a_band_when_perfect(self):
        rows = _rows(40, 0.95, "supports", "supports")
        ch = tt.fit_tau(rows, min_acc=0.90, min_coverage=0.2, min_n=5)
        self.assertIsNotNone(ch)
        self.assertGreaterEqual(ch["auto_acc"], 0.90)

    def test_within_strong_dataset_passes(self):
        rows = _rows(60, 0.95, "supports", "supports")
        rep = tt.within(rows, min_acc=0.90, min_coverage=0.2, splits=8, dev_frac=0.6)
        self.assertEqual(rep["splits"], 8)
        self.assertEqual(rep["holdout_pass_rate"], 1.0)

    def test_within_weak_dataset_fails(self):
        rows = _rows(60, 0.95, "refutes", "supports")
        rep = tt.within(rows, min_acc=0.90, min_coverage=0.2, splits=8, dev_frac=0.6)
        self.assertEqual(rep["fit_rate"], 0.0)  # nothing to fit on weak data

    def test_cross_matrix_shape_and_pass_flags(self):
        a = _rows(50, 0.95, "supports", "supports")
        b = _rows(50, 0.95, "refutes", "supports")
        rep = tt.cross({"good": a, "bad": b}, min_acc=0.90, min_coverage=0.2)
        m = rep["matrix"]
        self.assertIn("fit_tau", m["good"])
        self.assertTrue(m["good"]["good"]["pass"])
        self.assertFalse(m["good"]["bad"]["pass"])

    def test_cli_real_fixture(self):
        if not os.path.exists(CANTO):
            self.skipTest("fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "tt.json")
            rc = tt.main(["--probs", "canto360=" + CANTO, "--splits", "5", "--out", out])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertIn("within", d)
            self.assertIn("cross", d)
            self.assertIn("canto360", d["within"])


if __name__ == "__main__":
    unittest.main()
