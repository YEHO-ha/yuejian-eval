"""Cantonese span scenarios (V9 L26-L29 artefacts) must load, run end-to-end and report honest numbers.

Pins the two-artefact decision from L28/L29: one weight cannot serve both version-check and numeric-misattribution, so
the config ships two scenarios; and the row-level probabilities are saturated, so temperature must stay 1.0 instead of
being "fitted" into a degenerate sharper-everything optimum.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import service_config  # noqa: E402
import span_dump  # noqa: E402

CFG = os.path.join(HERE, "examples", "service_configs_span_yue.json")


class SpanYueScenarioTest(unittest.TestCase):
    def test_config_loads_with_refit_required_and_temp_one(self):
        got = service_config.load(CFG)
        self.assertEqual(sorted(got), ["C_span_yue_misattr", "C_span_yue_version_check"])
        for name, sc in got.items():
            self.assertEqual(sc["mode"], "binary")
            self.assertAlmostEqual(sc["temp"], 1.0, places=6)
            self.assertTrue(os.path.exists(sc["probs"]), "missing probs for %s" % name)
            self.assertIsNotNone(sc["calib"])
            self.assertEqual(sc["calib"]["policy"], "refit_required")
            self.assertEqual(sc["calib"]["domain"], "yue")

    def test_probs_carry_row_level_shape_and_gold_counts(self):
        got = service_config.load(CFG)
        want = {"C_span_yue_version_check": (800, 532), "C_span_yue_misattr": (870, 435)}
        for name, (n, pos) in want.items():
            with open(got[name]["probs"], encoding="utf-8") as fh:
                rows = [json.loads(l) for l in fh if l.strip()]
            self.assertEqual(len(rows), n)
            self.assertEqual(sum(1 for r in rows if r["gold"] == "span"), pos)
            for r in rows[:5]:
                self.assertEqual(r["order"], ["no_span", "span"])
                self.assertEqual(len(r["probs"]), 2)
                self.assertAlmostEqual(sum(r["probs"]), 1.0, places=5)

    def test_pipeline_runs_both_scenarios_and_reports_honest_acc(self):
        out = tempfile.mkdtemp(prefix="span_yue_")
        proc = subprocess.run([sys.executable, os.path.join(HERE, "tools", "service_pipeline.py"),
                               "--config", CFG, "--out-dir", out],
                              capture_output=True, text=True, cwd=HERE)
        self.assertEqual(proc.returncode, 0, proc.stderr[-2000:])
        vc = json.load(open(os.path.join(out, "C_span_yue_version_check.json"), encoding="utf-8"))
        ma = json.load(open(os.path.join(out, "C_span_yue_misattr.json"), encoding="utf-8"))
        self.assertEqual(vc["n"], 800)
        self.assertEqual(ma["n"], 870)
        # version-check: near ceiling AND the conf gate may auto-archive nearly everything with zero mistakes.
        self.assertGreaterEqual(vc["model_acc"], 0.98)
        self.assertGreaterEqual(vc["auto"]["coverage"], 0.95)
        self.assertEqual(vc["auto"]["err_n"], 0)
        # numeric misattribution: usable but clearly weaker, and the SAME gate correctly refuses to auto-archive most
        # rows (that is the honest behaviour when the artefact is unsure) - so accuracy there is never presented alone.
        self.assertGreaterEqual(ma["model_acc"], 0.65)
        self.assertLess(ma["model_acc"], vc["model_acc"])
        self.assertLess(ma["auto"]["coverage"], 0.50)
        self.assertGreaterEqual(ma["auto"]["auto_acc"], 0.95)
        self.assertAlmostEqual(ma.get("temp", 1.0), 1.0, places=6)

    def test_row_prob_helper_is_pure_and_max(self):
        self.assertEqual(span_dump.row_prob([0.0, 0.4, 0.1]), 0.4)
        self.assertEqual(span_dump.row_prob([]), 0.0)
        rec = span_dump.row_record("x1", True, [0.1, 0.75])
        self.assertEqual(rec["gold"], "span")
        self.assertEqual(rec["order"], ["no_span", "span"])
        self.assertAlmostEqual(rec["probs"][1], 0.75, places=6)
        self.assertAlmostEqual(sum(rec["probs"]), 1.0, places=6)


if __name__ == "__main__":
    unittest.main()
