# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import results_dashboard as rd  # noqa: E402

KNOB = os.path.join(HERE, "tools", "knob_audit.py")
DASH = os.path.join(HERE, "tools", "results_dashboard.py")
DATA = os.path.join(HERE, "examples", "data", "n05_ref_eval.jsonl")
PROB = os.path.join(HERE, "examples", "data", "n05_ref_probs_s17.jsonl")


def _payload():
    return {"knob": {"down_insufficient": 0.5, "target": "supports"}, "summary": {
        "n_sets": 1, "mean_macro_delta_pp": 0.78, "any_harmful": False},
        "sets": [{"name": "n05", "n": 145, "macro_before": 0.8474, "macro_after": 0.8552,
                  "macro_delta_pp": 0.78, "harmful": False,
                  "per_class": {"supports": {"F1_before": 0.869, "F1_after": 0.860, "delta": -0.009},
                                "refutes": {"F1_before": 0.756, "F1_after": 0.771, "delta": 0.015},
                                "insufficient": {"F1_before": 0.917, "F1_after": 0.934, "delta": 0.017}}}]}


class Build(unittest.TestCase):
    def test_html_self_contained_and_has_data(self):
        doc = rd.build([_payload()], title="T")
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn("n05", doc)
        self.assertIn("无伤害", doc)
        # no external resources before <body> (self-contained)
        self.assertNotIn("http", doc.split("<body")[0])
        self.assertNotIn("<script", doc)
        self.assertIn("+0.78 pp", doc)

    def test_harm_shows_warning(self):
        p = _payload(); p["sets"][0]["harmful"] = True; p["sets"][0]["per_class"]["refutes"]["delta"] = -0.05
        doc = rd.build([p], title="T")
        self.assertIn("有类下跌", doc)

    def test_pipeline_knob_to_dashboard(self):
        d = tempfile.mkdtemp(); aj = os.path.join(d, "a.json"); hj = os.path.join(d, "d.html")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        pr = subprocess.run([sys.executable, KNOB, "--set", "n05|%s|%s" % (DATA, PROB),
                             "--down-insufficient", "0.5", "--out", aj],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        pr2 = subprocess.run([sys.executable, DASH, "--in", aj, "--out", hj],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        self.assertEqual(pr2.returncode, 0, pr2.stderr)
        out = json.loads(pr2.stdout)
        self.assertTrue(os.path.exists(out["out"]))
        self.assertTrue(out["self_contained"])
        html = open(hj, encoding="utf-8").read()
        self.assertIn("n05", html)


if __name__ == "__main__":
    unittest.main()
