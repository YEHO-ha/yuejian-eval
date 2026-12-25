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
        self.assertAlmostEqual(rep["by_noise"]["le_0.10"]["fp_rate"], 0.0172, places=3)
        self.assertEqual(rep["by_noise"]["le_0.10"]["n"], 58)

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
