# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import error_attrib as ea  # noqa: E402

TOOL = os.path.join(HERE, "tools", "error_attrib.py")
O = ["supports", "refutes", "insufficient"]


def _p(sup, ref, ins):
    return {"order": O, "probs": [sup, ref, ins]}


def _pw(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _build():
    data, v1, v2, v3 = [], [], [], []
    # high-overlap evidence (shares text with claim) vs low-overlap (disjoint)
    hi_c, hi_e = "公司营收增长百分之十", "公司营收增长百分之十确认"
    lo_c, lo_e = "公司营收增长", "天气晴朗适合出游散步"
    # 2 correct all views supports
    for _ in range(2):
        data.append({"claim": hi_c, "evidence": hi_e, "gold": "supports"})
        v1.append(_p(.9, .05, .05)); v2.append(_p(.85, .1, .05)); v3.append(_p(.88, .06, .06))
    # 2 recoverable (one view supports)
    for _ in range(2):
        data.append({"claim": hi_c, "evidence": hi_e, "gold": "supports"})
        v1.append(_p(.9, .05, .05)); v2.append(_p(.2, .1, .7)); v3.append(_p(.1, .1, .8))
    # 2 unstable (all non-label but differing alt)
    for _ in range(2):
        data.append({"claim": hi_c, "evidence": hi_e, "gold": "supports"})
        v1.append(_p(.1, .1, .8)); v2.append(_p(.1, .8, .1)); v3.append(_p(.1, .1, .8))
    # 2 hard_representation (all non-label same alt insuff, high overlap)
    for _ in range(2):
        data.append({"claim": hi_c, "evidence": hi_e, "gold": "supports"})
        v1.append(_p(.05, .05, .9)); v2.append(_p(.05, .05, .9)); v3.append(_p(.05, .05, .9))
    # 2 suspected_label_noise (all non-label same alt, low overlap)
    for _ in range(2):
        data.append({"claim": lo_c, "evidence": lo_e, "gold": "supports"})
        v1.append(_p(.05, .05, .9)); v2.append(_p(.05, .05, .9)); v3.append(_p(.05, .05, .9))
    return data, [v1, v2, v3]


class Unit(unittest.TestCase):
    def test_buckets(self):
        data, views = _build()
        rep = ea.triage(data, views, "supports", overlap_min=0.2)
        b = rep["buckets"]
        self.assertEqual(b["correct_multiview"]["n"], 2)
        self.assertEqual(b["recoverable_multiview"]["n"], 2)
        self.assertEqual(b["unstable"]["n"], 2)
        self.assertEqual(b["hard_representation"]["n"], 2)
        self.assertEqual(b["suspected_label_noise"]["n"], 2)
        self.assertEqual(rep["label_total"], 10)
        # recall if exclude suspected = 2 correct / (10-2) = .25
        self.assertAlmostEqual(rep["recall_if_exclude_suspected"], 0.25, places=3)

    def test_requires_two_views(self):
        data, views = _build()
        with self.assertRaises(ValueError):
            ea.triage(data, views[:1], "supports")


class Cli(unittest.TestCase):
    def test_cli_triage(self):
        data, views = _build()
        d = tempfile.mkdtemp()
        dp = os.path.join(d, "data.jsonl")
        _pw(dp, data)
        ps = []
        for j, v in enumerate(views):
            p = os.path.join(d, "v%d.jsonl" % j); _pw(p, v); ps.append(p)
        cmd = [sys.executable, TOOL, "triage", "--data", dp, "--label", "supports"]
        for p in ps:
            cmd += ["--probs", p]
        pr = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        rep = json.loads(pr.stdout)
        self.assertEqual(rep["buckets"]["suspected_label_noise"]["n"], 2)


if __name__ == "__main__":
    unittest.main()
