# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import calib_audit_report as cr  # noqa: E402

TOOL = os.path.join(HERE, "tools", "calib_audit_report.py")
O = ["supports", "refutes", "insufficient"]


def _p(s, r, i):
    return {"order": O, "probs": [s, r, i]}


def _data():
    d = []
    for _ in range(6):
        d.append({"claim": "公司营收增长百分之十", "evidence": "公司营收增长百分之十确认", "gold": "supports"})
    for _ in range(4):
        d.append({"claim": "营收", "evidence": "天气晴朗适合出游", "gold": "insufficient"})
    for _ in range(2):
        d.append({"claim": "营收", "evidence": "营收", "gold": "refutes"})
    return d


def _v1():
    # over-abstain supports -> auto-calib enabled
    return [_p(.40, .05, .55) for _ in range(6)] + [_p(.10, .05, .85) for _ in range(4)] + [_p(.10, .80, .10) for _ in range(2)]


def _v2():
    return [_p(.9, .05, .05) for _ in range(6)] + [_p(.10, .05, .85) for _ in range(4)] + [_p(.10, .80, .10) for _ in range(2)]


class Unit(unittest.TestCase):
    def test_build_single_view(self):
        rep = cr.build(_data(), [_v1()], "supports")
        self.assertEqual(rep["views"], 1)
        self.assertIn("auto_calib", rep)
        self.assertTrue(rep["auto_calib"]["enabled"])
        self.assertNotIn("triage", rep)

    def test_build_multiview_has_triage(self):
        rep = cr.build(_data(), [_v1(), _v2()], "supports")
        self.assertIn("triage", rep)
        self.assertEqual(rep["triage"]["label"], "supports")

    def test_len_mismatch(self):
        with self.assertRaises(ValueError):
            cr.build(_data(), [_v1()[:3]], "supports")


class Cli(unittest.TestCase):
    def test_cli_html(self):
        d = tempfile.mkdtemp()
        dp = os.path.join(d, "data.jsonl"); open(dp, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in _data()))
        p1 = os.path.join(d, "v1.jsonl"); open(p1, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in _v1()))
        p2 = os.path.join(d, "v2.jsonl"); open(p2, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in _v2()))
        html = os.path.join(d, "r.html")
        pr = subprocess.run([sys.executable, TOOL, "--data", dp, "--probs", p1, "--probs", p2,
                             "--label", "supports", "--html", html], capture_output=True, text=True)
        self.assertEqual(pr.returncode, 0, pr.stderr)
        self.assertTrue(os.path.exists(html))
        body = open(html, encoding="utf-8").read()
        self.assertIn("自动校准", body)
        self.assertIn("标签噪声分桶", body)


if __name__ == "__main__":
    unittest.main()
