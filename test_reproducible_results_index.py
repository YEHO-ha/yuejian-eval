# -*- coding: utf-8 -*-
"""Guard the Reproducible Results index against drift: every referenced example
file must exist, and the rows whose commands are fully offline must still print
the documented numbers."""
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = os.path.join(HERE, "docs", "REPRODUCIBLE_RESULTS.md")


def _run(args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    pr = subprocess.run([sys.executable] + args, capture_output=True, text=True,
                        encoding="utf-8", errors="replace", cwd=HERE, env=env)
    if pr.returncode != 0:
        raise AssertionError("cmd failed: %r\n%s\n%s" % (args, pr.stdout, pr.stderr))
    return pr.stdout


class Index(unittest.TestCase):
    def test_referenced_files_exist(self):
        s = open(DOC, encoding="utf-8").read()
        refs = set(re.findall(r"(examples/[\w./-]+\.jsonl?)", s))
        self.assertTrue(refs, "no example refs found")
        missing = [r for r in sorted(refs) if not os.path.exists(os.path.join(HERE, r))]
        self.assertEqual(missing, [], "dangling example refs in REPRODUCIBLE_RESULTS.md: %s" % missing)

    def test_row7_calib_auto_target_refutes(self):
        out = _run(["tools/calib_auto.py", "--probs", "examples/data/n05_ref_probs_s17.jsonl",
                    "--target-class", "refutes", "--down-insufficient", "0.5"])
        d = json.loads(out.strip().splitlines()[-1])
        self.assertTrue(d["enabled"])
        self.assertEqual(d["target_class"], "refutes")
        self.assertAlmostEqual(d["macro_f1_after"], 0.8561, places=4)
        self.assertAlmostEqual(d["delta_pp"], 0.87, places=2)

    def test_row8_service_config_autocalib(self):
        out = _run(["tools/service_pipeline.py", "--config", "examples/service_autocalib_demo.json"])
        rep = json.loads(out)["scenarios"]["A_yue_tristate_autocalib"]
        self.assertEqual(rep["n"], 145)
        self.assertAlmostEqual(rep["model_acc"], 0.8621, places=4)
        self.assertEqual(rep["auto_calib"]["target_class"], "insufficient")
        self.assertAlmostEqual(rep["auto"]["coverage"], 0.7931, places=4)
        self.assertAlmostEqual(rep["auto"]["auto_acc"], 0.9304, places=4)

    def test_row9_knob_audit(self):
        out = _run(["tools/knob_audit.py", "--set",
                    "n05|examples/data/n05_ref_eval.jsonl|examples/data/n05_ref_probs_s17.jsonl",
                    "--down-insufficient", "0.5"])
        rep = json.loads(out)
        s = rep["sets"][0]
        self.assertAlmostEqual(s["macro_before"], 0.8474, places=4)
        self.assertAlmostEqual(s["macro_after"], 0.8552, places=4)
        self.assertFalse(s["harmful"])
        self.assertEqual(rep["summary"]["n_sets"], 1)

    def test_row10_service_v9_policy_yue(self):
        out = _run(["tools/service_pipeline.py", "--config", "examples/service_v9_policy.json"])
        s = json.loads(out)["scenarios"]["YUE_tristate_knob_on"]
        self.assertEqual(s["n"], 145)
        self.assertEqual(s["conf"], 0.95)
        self.assertAlmostEqual(s["auto"]["coverage"], 0.7103, places=4)
        self.assertAlmostEqual(s["auto"]["auto_acc"], 0.9612, places=4)
        # the down-insufficient knob is applied (down_insufficient recorded) even though boost disabled
        self.assertEqual(s["auto_calib"]["down_insufficient"], 0.5)
        self.assertEqual(s["auto_calib"]["target_class"], "insufficient")


if __name__ == "__main__":
    unittest.main()
