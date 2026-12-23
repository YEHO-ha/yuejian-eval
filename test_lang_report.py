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


if __name__ == "__main__":
    unittest.main()
