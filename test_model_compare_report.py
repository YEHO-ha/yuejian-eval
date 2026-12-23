# -*- coding: utf-8 -*-
"""Tests for model_compare_report (two-model comparison -> offline HTML)."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from tools import model_compare_report as mc  # noqa: E402

LAB = ["supports", "refutes", "insufficient"]


def _dump(items):
    return {i: {"id": i, "gold": g, "order": LAB, "probs": p} for i, g, p in items}


class ModelCompareReportTest(unittest.TestCase):
    def test_build_spec_paired(self):
        a = _dump([("1", "supports", [0.9, 0.05, 0.05]),
                   ("2", "refutes", [0.8, 0.1, 0.1]),      # a wrong (argmax sup)
                   ("3", "supports", [0.6, 0.3, 0.1])])
        b = _dump([("1", "supports", [0.9, 0.05, 0.05]),
                   ("2", "refutes", [0.2, 0.7, 0.1]),      # b right
                   ("3", "supports", [0.6, 0.3, 0.1])])
        spec, m = mc.build_spec(a, b, name_a="A", name_b="B")
        self.assertEqual(m["n"], 3)
        # A wrong on item 2, B right -> mcnemar c=1,b=0
        self.assertEqual(m["mcnemar"]["c"], 1)
        self.assertEqual(m["mcnemar"]["b"], 0)
        self.assertAlmostEqual(m["acc"]["A"], round(2 / 3, 4))
        self.assertAlmostEqual(m["acc"]["B"], 1.0)
        types = [bl["type"] for bl in spec["blocks"]]
        self.assertEqual(types[0], "text")
        self.assertIn("table", types)
        self.assertIn("bars", types)

    def test_by_domain(self):
        a = _dump([("1", "supports", [0.9, 0.05, 0.05]),
                   ("2", "refutes", [0.2, 0.7, 0.1])])
        b = _dump([("1", "supports", [0.9, 0.05, 0.05]),
                   ("2", "refutes", [0.2, 0.7, 0.1])])
        data = [{"id": "1", "domain": "X"}, {"id": "2", "domain": "Y"}]
        spec, _ = mc.build_spec(a, b, data_rows=data, by="domain")
        titles = [bl["title"] for bl in spec["blocks"]]
        self.assertIn("By domain", titles)

    def _mk(self, n, a_wrong, b_wrong):
        A, B = {}, {}
        for i in range(n):
            rid = str(i)
            if i < a_wrong:            # A wrong (predicts refutes), B right -> discordant c
                A[rid] = {"id": rid, "gold": "supports", "order": LAB, "probs": [0.05, 0.9, 0.05]}
                B[rid] = {"id": rid, "gold": "supports", "order": LAB, "probs": [0.9, 0.05, 0.05]}
            elif i < a_wrong + b_wrong:  # B wrong -> discordant b
                A[rid] = {"id": rid, "gold": "supports", "order": LAB, "probs": [0.9, 0.05, 0.05]}
                B[rid] = {"id": rid, "gold": "supports", "order": LAB, "probs": [0.05, 0.9, 0.05]}
            else:
                A[rid] = {"id": rid, "gold": "supports", "order": LAB, "probs": [0.9, 0.05, 0.05]}
                B[rid] = {"id": rid, "gold": "supports", "order": LAB, "probs": [0.9, 0.05, 0.05]}
        return A, B

    def test_mde_flags_small_diff_not_detectable(self):
        A, B = self._mk(600, a_wrong=33, b_wrong=27)   # pi_d=.10, diff=-1pp << MDE~4pp
        spec, m = mc.build_spec(A, B, name_a="A", name_b="B")
        self.assertIsNotNone(m["mde_pp"])
        self.assertIn("NOT detectable", m["claim"])

    def test_mde_flags_large_diff_detectable(self):
        A, B = self._mk(600, a_wrong=90, b_wrong=0)   # 15pp diff, pi_d=.15 -> far above MDE
        spec, m = mc.build_spec(A, B, name_a="A", name_b="B")
        self.assertIsNotNone(m["mde_pp"])
        self.assertIn("detectable at 80%", m["claim"])

    def test_offline_html_no_network(self):
        a = _dump([("1", "supports", [0.9, 0.05, 0.05])])
        b = _dump([("1", "supports", [0.9, 0.05, 0.05])])
        spec, _ = mc.build_spec(a, b)
        out = mc.write_report(spec, os.path.join(tempfile.mkdtemp(), "c.html"))
        text = open(str(out), encoding="utf-8").read()
        self.assertIn("<table", text)
        self.assertIn("<svg", text)
        self.assertNotIn("http://", text)
        self.assertNotIn("https://", text)

    def test_cli_end_to_end(self):
        d = tempfile.mkdtemp()
        ap = os.path.join(d, "a.jsonl")
        bp = os.path.join(d, "b.jsonl")
        dp = os.path.join(d, "d.jsonl")
        with open(ap, "w", encoding="utf-8") as fh:
            for r in _dump([("1", "supports", [0.9, 0.05, 0.05]),
                            ("2", "refutes", [0.8, 0.1, 0.1])]).values():
                fh.write(json.dumps(r) + "\n")
        with open(bp, "w", encoding="utf-8") as fh:
            for r in _dump([("1", "supports", [0.9, 0.05, 0.05]),
                            ("2", "refutes", [0.2, 0.7, 0.1])]).values():
                fh.write(json.dumps(r) + "\n")
        with open(dp, "w", encoding="utf-8") as fh:
            for r in [{"id": "1", "domain": "X"}, {"id": "2", "domain": "X"}]:
                fh.write(json.dumps(r) + "\n")
        out = os.path.join(d, "c.html")
        rc = mc.main(["--a", ap, "--b", bp, "--data", dp, "--by", "domain", "--out", out])
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.exists(out))
        self.assertIn("<svg", open(out, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
