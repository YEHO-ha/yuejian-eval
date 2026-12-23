"""lang_report: cross-language/condition diagnostic -> offline self-contained HTML."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import lang_report as lr  # noqa: E402

A = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")
B = os.path.join(HERE, "examples", "canto_legal", "canto_test360_g34arm_probs.jsonl")


def _rows(n, conf, gold, pred):
    out = []
    for i in range(n):
        rest = (1.0 - conf) / 2
        probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
                 "insufficient": [rest, rest, conf]}[pred]
        out.append({"id": str(i), "gold": gold, "order": ["supports", "refutes", "insufficient"], "probs": probs})
    return out


class LangReportTest(unittest.TestCase):
    def test_build_has_both_arms_and_shift(self):
        a = _rows(40, 0.95, "supports", "supports")
        b = _rows(40, 0.95, "refutes", "supports")
        rep = lr.build("good", a, "bad", b, min_acc=0.85, min_coverage=0.2)
        self.assertEqual(rep["a"]["name"], "good")
        self.assertEqual(rep["b"]["name"], "bad")
        self.assertIn("transitions", rep["shift"])
        self.assertGreaterEqual(rep["a"]["acc"], 0.0)

    def test_html_is_self_contained_and_named(self):
        a = _rows(40, 0.95, "supports", "supports")
        b = _rows(40, 0.95, "refutes", "supports")
        rep = lr.build("zhA", a, "yueB", b)
        h = lr.render_html(rep, "测试报告")
        low = h.lower()
        self.assertIn("zhA", h)
        self.assertIn("yueB", h)
        for bad in ("http://", "https://", "<iframe", "<script src", "<link"):
            self.assertNotIn(bad, low)
        self.assertIn("aurc", low)

    def test_real_fixture_end_to_end(self):
        if not (os.path.exists(A) and os.path.exists(B)):
            self.skipTest("fixture missing")
        with tempfile.TemporaryDirectory() as td:
            htmlp = os.path.join(td, "r.html"); outp = os.path.join(td, "r.json")
            rc = lr.main(["--a", "g18=" + A, "--b", "g34=" + B, "--min-acc", "0.85",
                          "--min-coverage", "0.2", "--html", htmlp, "--out", outp])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.exists(htmlp))
            with open(outp, encoding="utf-8") as fh:
                d = json.load(fh)
            self.assertIn("a", d); self.assertIn("b", d); self.assertIn("shift", d)
            with open(htmlp, encoding="utf-8") as fh:
                h = fh.read()
            self.assertNotIn("https://", h.lower())

    def test_band_table_and_rule_pass(self):
        # perfect high-confidence arm passes the rule; low-confidence arm does not
        good = _rows(50, 0.97, "supports", "supports")
        bad = [{"id": str(i), "gold": "supports", "order": ["supports", "refutes", "insufficient"],
                "probs": [0.40, 0.30, 0.30]} for i in range(50)]
        rep = lr.build("good", good, "bad", bad, min_acc=0.90, min_coverage=0.2)
        self.assertTrue(rep["a"]["rule_pass"])
        self.assertFalse(rep["b"]["rule_pass"])
        self.assertEqual(len(rep["a"]["band_table"]), 4)
        b90 = [b for b in rep["a"]["band_table"] if abs(b["tau"] - 0.90) < 1e-9][0]
        self.assertAlmostEqual(b90["auto_acc"], 1.0)
        self.assertIsNotNone(b90["auto_acc_wilson"])

    def test_no_arm_headline(self):
        bad = [{"id": str(i), "gold": "supports", "order": ["supports", "refutes", "insufficient"],
                "probs": [0.40, 0.30, 0.30]} for i in range(50)]
        rep = lr.build("x", bad, "y", bad, min_acc=0.99, min_coverage=0.9)
        self.assertIn("do not claim a band", rep["headline"])

    def test_html_shows_band_section(self):
        a = _rows(40, 0.95, "supports", "supports")
        b = _rows(40, 0.95, "refutes", "supports")
        rep = lr.build("zhA", a, "yueB", b)
        h = lr.render_html(rep)
        self.assertIn("置信阈值带", h)
        self.assertIn("95%CI", h)
        self.assertIn("不报 best top-k 切片", h)


if __name__ == "__main__":
    unittest.main()
