# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import robust_screen as rs  # noqa: E402

TOOL = os.path.join(HERE, "tools", "robust_screen.py")
DATA = os.path.join(HERE, "examples", "data")


class ConstructTest(unittest.TestCase):
    def test_same_page_pairs_and_skip_singletons(self):
        sents = [
            {"pageid": 1, "revid": 11, "sentence": "甲乙丙丁戊己庚辛壬癸子丑"},
            {"pageid": 1, "revid": 12, "sentence": "寅卯辰巳午未申酉戌亥天地"},
            {"pageid": 1, "revid": 13, "sentence": "春夏秋冬东南西北中發白元"},
            {"pageid": 2, "revid": 21, "sentence": "壹貳參肆伍陸柒捌玖拾佰仟"},  # singleton page -> skipped
        ]
        c = rs.construct_candidates(sents)
        self.assertEqual(len(c), 3)  # 3 sentences in page 1, each gets one candidate
        for x in c:
            self.assertTrue(x["_NOT_gold"])
            self.assertEqual(x["assumed_relation"], "insufficient")
            self.assertNotEqual(x["claim"], x["evidence"])
            self.assertIn("char_jaccard", x)
        self.assertTrue(all(x["claim_pageid"] == 1 for x in c))

    def test_len_filter(self):
        sents = [
            {"pageid": 1, "revid": 1, "sentence": "短"},
            {"pageid": 1, "revid": 2, "sentence": "也短"},
            {"pageid": 1, "revid": 3, "sentence": "这是一句足够长的自然语言测试句子内容"},
            {"pageid": 1, "revid": 4, "sentence": "这也是一句足够长的自然语言测试句子内容二"},
        ]
        c = rs.construct_candidates(sents, min_len=12)
        self.assertTrue(all(len(x["claim"]) >= 12 for x in c))

    def test_char_jaccard(self):
        self.assertEqual(rs.char_jaccard("abc", "abc"), 1.0)
        self.assertEqual(rs.char_jaccard("ab", "cd"), 0.0)


class ScreenTest(unittest.TestCase):
    def test_argmax(self):
        self.assertEqual(rs.argmax_label([0.1, 0.2, 0.7], ["a", "b", "c"]), "c")
        self.assertIsNone(rs.argmax_label([], ["a"]))

    def test_fp_and_stratify(self):
        cands = [
            {"id": "a", "assumed_relation": "insufficient", "char_jaccard": 0.05},
            {"id": "b", "assumed_relation": "insufficient", "char_jaccard": 0.50},
        ]
        probs = [
            {"id": "a", "order": ["supports", "refutes", "insufficient"], "probs": [0.05, 0.05, 0.90]},
            {"id": "b", "order": ["supports", "refutes", "insufficient"], "probs": [0.80, 0.10, 0.10]},
        ]
        rep = rs.screen(cands, probs, thresholds=(0.10,))
        self.assertEqual(rep["n"], 2)
        self.assertEqual(rep["false_positives"], 1)
        self.assertAlmostEqual(rep["false_positive_rate"], 0.5, places=4)
        self.assertEqual(rep["by_noise"]["le_0.10"]["fp"], 0)   # clean item correct
        self.assertEqual(rep["by_noise"]["gt_0.10"]["fp"], 1)   # noisy item FP
        self.assertTrue(rep["_NOT_gold"])

    def test_gate_accepts_only_confident(self):
        cands = [
            {"id": "a", "assumed_relation": "insufficient", "char_jaccard": 0.05},
            {"id": "b", "assumed_relation": "insufficient", "char_jaccard": 0.50},
        ]
        probs = [
            {"id": "a", "order": ["supports", "refutes", "insufficient"], "probs": [0.05, 0.05, 0.90]},
            {"id": "b", "order": ["supports", "refutes", "insufficient"], "probs": [0.80, 0.10, 0.10]},
        ]
        rep = rs.screen(cands, probs, thresholds=(0.10,), gate_conf=0.85, gate_margin=0.0)
        g = rep["gate"]
        self.assertEqual(g["overall"]["accepted_n"], 1)          # only confident clean item a passes
        self.assertEqual(g["overall"]["accepted_error"], 0.0)    # and it is correct
        self.assertAlmostEqual(g["by_noise"]["le_0.10"]["coverage"], 1.0, places=4)
        self.assertEqual(g["by_noise"]["gt_0.10"]["accepted_n"], 0)  # low-conf noisy item not accepted
        self.assertIn("mean_conf", rep)
        self.assertIn("mean_margin", rep)


class CliTest(unittest.TestCase):
    def test_screen_on_shipped_real_data(self):
        d = tempfile.mkdtemp()
        op = os.path.join(d, "r.json")
        r = subprocess.run([sys.executable, TOOL, "screen",
                            "--cands", os.path.join(DATA, "s2_cands_110.jsonl"),
                            "--probs", os.path.join(DATA, "s2_g25_probs.jsonl"),
                            "--thresholds", "0.10", "--out", op],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.load(open(op, encoding="utf-8"))
        self.assertEqual(rep["n"], 110)
        self.assertAlmostEqual(rep["false_positive_rate"], 0.2091, places=3)
        self.assertAlmostEqual(rep["by_noise"]["le_0.10"]["fp_rate"], 0.0182, places=3)
        self.assertEqual(rep["by_noise"]["le_0.10"]["n"], 55)

    def test_gate_on_shipped_real_data(self):
        d = tempfile.mkdtemp()
        op = os.path.join(d, "g.json")
        r = subprocess.run([sys.executable, TOOL, "screen",
                            "--cands", os.path.join(DATA, "s2_cands_110.jsonl"),
                            "--probs", os.path.join(DATA, "s2_g25_probs.jsonl"),
                            "--thresholds", "0.10", "--gate-conf", "0.90", "--gate-margin", "0.00",
                            "--out", op],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        rep = json.load(open(op, encoding="utf-8"))
        g = rep["gate"]["by_noise"]["le_0.10"]
        self.assertAlmostEqual(g["coverage"], 0.9273, places=3)   # 51/55 clean items auto-accepted
        self.assertEqual(g["accepted_n"], 51)
        self.assertEqual(g["accepted_error"], 0.0)                # 0 errors on accepted clean items
        self.assertAlmostEqual(rep["gate"]["overall"]["accepted_error"], 0.0746, places=3)

    def test_construct_cli(self):
        d = tempfile.mkdtemp()
        sp = os.path.join(d, "s.jsonl")
        rows = [
            {"pageid": 1, "revid": 1, "sentence": "第一句足够长的自然粤语句内容一"},
            {"pageid": 1, "revid": 2, "sentence": "第二句足够长的自然粤语句内容二"},
        ]
        with open(sp, "w", encoding="utf-8") as f:
            for x in rows:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        op = os.path.join(d, "c.jsonl")
        r = subprocess.run([sys.executable, TOOL, "construct", "--sentences", sp, "--out", op],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        cands = [json.loads(l) for l in open(op, encoding="utf-8") if l.strip()]
        self.assertEqual(len(cands), 2)


if __name__ == "__main__":
    unittest.main()
