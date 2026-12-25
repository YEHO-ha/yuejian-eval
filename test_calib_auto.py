# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import calib_auto as ca  # noqa: E402

TOOL = os.path.join(HERE, "tools", "calib_auto.py")
DATA = os.path.join(HERE, "examples", "data")
O = ["supports", "refutes", "insufficient"]


def _rows(spec):
    return [{"id": str(i), "order": O, "probs": p, "gold": g} for i, (p, g) in enumerate(spec)]


class Unit(unittest.TestCase):
    def test_enabled_low_proxy_boosts_and_improves(self):
        spec = []
        for _ in range(6):
            spec.append(([0.40, 0.05, 0.55], "supports"))   # over-abstained to insufficient
        for _ in range(4):
            spec.append(([0.10, 0.05, 0.85], "insufficient"))
        for _ in range(2):
            spec.append(([0.10, 0.80, 0.10], "refutes"))
        rep, preds = ca.calibrate(_rows(spec))
        self.assertTrue(rep["enabled"])
        self.assertGreater(rep["proxies"]["mean_p_supports"], 0)
        self.assertLess(rep["proxies"]["mean_p_supports"], 0.28)
        self.assertEqual(rep["boosted_rows"], 6)
        self.assertGreater(rep["macro_f1_after"], rep["macro_f1_before"])
        # the 6 refutes->insufficient support rows now predicted supports
        self.assertEqual(sum(1 for p in preds if p["pred"] == "supports"), 6)

    def test_disabled_high_proxy_unchanged(self):
        spec = [([0.80, 0.10, 0.10], "supports") for _ in range(12)]
        rep, preds = ca.calibrate(_rows(spec))
        self.assertFalse(rep["enabled"])
        self.assertEqual(rep["boosted_rows"], 0)
        self.assertTrue(all(p["pred"] == "supports" for p in preds))
        self.assertEqual(rep["macro_f1_before"], rep["macro_f1_after"])

    def test_guard_skips_far_behind_supports(self):
        # p_supports far from top -> not boosted even when enabled
        spec = [([0.05, 0.05, 0.90], "insufficient") for _ in range(10)]
        rep, preds = ca.calibrate(_rows(spec))
        # mean p_sup .05 < .28 -> enabled, but guard ratio .6*0.9=.54 > .05 -> no boost
        self.assertTrue(rep["enabled"])
        self.assertEqual(rep["boosted_rows"], 0)

    def test_down_insufficient_recovers_abstained_supports(self):
        # over-abstained to insufficient; mean p_sup .30 >= .28 -> boost disabled;
        # suppressing insufficient (x0.4) alone recovers supports.
        spec = [([0.30, 0.05, 0.65], "supports") for _ in range(10)]
        rep, preds = ca.calibrate(_rows(spec), trigger=0.28, down_insufficient=0.4)
        self.assertFalse(rep["enabled"])
        self.assertGreater(rep["down_insufficient_changed"], 0)
        self.assertGreater(rep["macro_f1_after"], rep["macro_f1_before"])
        self.assertTrue(all(p["pred"] == "supports" for p in preds))

    def test_down_insufficient_off_unchanged(self):
        spec = [([0.30, 0.05, 0.65], "insufficient") for _ in range(10)]
        rep1, p1 = ca.calibrate(_rows(spec), down_insufficient=1.0)
        self.assertEqual(rep1["down_insufficient_changed"], 0)
        # stays insufficient baseline
        self.assertTrue(all(x["pred"] == "insufficient" for x in p1))


class Cli(unittest.TestCase):
    def test_shipped_n05_disabled(self):
        d = tempfile.mkdtemp()
        rep_path = os.path.join(d, "r.json")
        pr = subprocess.run([sys.executable, TOOL, "--probs",
                             os.path.join(DATA, "n05_ref_probs_s17.jsonl"), "--out", rep_path],
                            capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        rep = json.load(open(rep_path, encoding="utf-8"))
        # n05 mean p_supports ~.345 > .28 -> disabled (does not distort an already-balanced set)
        self.assertFalse(rep["enabled"])
        self.assertGreater(rep["proxies"]["mean_p_supports"], 0.28)


if __name__ == "__main__":
    unittest.main()
