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


if __name__ == "__main__":
    unittest.main()
