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
DATA = os.path.join(HERE, "examples", "data")


class UnitTest(unittest.TestCase):
    def test_bigram_overlap_and_digit_coverage(self):
        self.assertEqual(ea.digit_coverage("1961年", "在1961年合成"), 1.0)
        self.assertEqual(ea.digit_coverage("1961年", "毫无数字"), 0.0)
        self.assertIsNone(ea.digit_coverage("无数字", "x"))
        self.assertAlmostEqual(ea.bigram_overlap("甲乙丙", "甲乙丙"), 1.0)
        self.assertEqual(ea.bigram_overlap("", "x"), 0.0)

    def test_diagnose_buckets(self):
        data = [
            {"id": "0", "claim": "甲校在2003年设立", "evidence": "甲校在2003年设立新校区", "gold": "refutes"},  # overlap high -> fine
            {"id": "1", "claim": "乙地人口500万", "evidence": "无关的一句话在这里", "gold": "refutes"},        # sparse -> artifact
            {"id": "2", "claim": "丙", "evidence": "丙", "gold": "refutes"},                                # correct
        ]
        o = ["supports", "refutes", "insufficient"]
        probs = [
            {"id": "0", "order": o, "probs": [0.8, 0.1, 0.1]},   # -> supports (error)
            {"id": "1", "order": o, "probs": [0.1, 0.1, 0.8]},   # -> insufficient (sparse error)
            {"id": "2", "order": o, "probs": [0.1, 0.8, 0.1]},   # -> refutes (correct)
        ]
        rep = ea.diagnose(data, probs, "refutes", overlap_min=0.20, digitcov_min=0.5)
        b = rep["label_buckets"]
        self.assertEqual(b["correct"]["n"], 1)
        self.assertEqual(b["error/fine_conflict_missed"]["n"], 1)
        self.assertEqual(b["error/low_evidence_artifact"]["n"], 1)
        self.assertEqual(b["error/low_evidence_artifact"]["pred_dist"].get("insufficient"), 1)


class CliTest(unittest.TestCase):
    def test_shipped_n05_refutes(self):
        d = tempfile.mkdtemp()
        op = os.path.join(d, "r.json")
        r = subprocess.run([sys.executable, TOOL, "diagnose",
                            "--data", os.path.join(DATA, "n05_ref_eval.jsonl"),
                            "--probs", os.path.join(DATA, "n05_ref_probs_s17.jsonl"),
                            "--label", "refutes", "--out", op],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.load(open(op, encoding="utf-8"))
        self.assertEqual(rep["n"], 145)
        # reproduces research r461 (s17)
        self.assertEqual(rep["accuracy"], 0.8552)
        self.assertEqual(rep["macro_f1"], 0.8474)
        self.assertEqual(rep["per_class"]["refutes"]["R"], 0.6458)
        # r462 diagnostic (thresholded attribution)
        b = rep["label_buckets"]
        self.assertEqual(b["correct"]["n"], 31)
        self.assertEqual(b["error/low_evidence_artifact"]["n"], 6)
        self.assertEqual(b["error/fine_conflict_missed"]["n"], 11)
        self.assertEqual(b["error/fine_conflict_missed"]["pred_dist"].get("supports"), 9)


if __name__ == "__main__":
    unittest.main()
