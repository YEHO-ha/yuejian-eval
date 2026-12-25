"""Tests for tools/contamination_audit.py.

What matters here: the four tiers stay independent (so a report can say *which* kind of leakage happened),
whitespace-only differences still count as the same text (the usual Chinese-corpus trap), the near-duplicate
tier is only a hint, and `--fail-on exact_claim` really does gate a release.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import contamination_audit as ca  # noqa: E402


def dump(rows, name):
    d = tempfile.mkdtemp()
    path = os.path.join(d, name)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


LONG = "永康街是位於北臺灣臺北市大安區的一條著名美食街，以眾多特色小吃與餐廳聞名於世，每逢週末假日總是擠滿了來自各地的觀光客與老饕前來品嚐。"

TRAIN = [
    {"claim": "永康街是位於北臺灣的著名美食街。", "evidence": "永康街是位於臺灣台北市大安區的著名美食街。"},
    {"claim": "拉巴斯縣是美國亞利桑那州西部的一個縣。", "evidence": "拉巴斯縣是美國亞利桑那州西部的一個縣，西鄰加利福尼亞州。"},
    {"claim": LONG, "evidence": "長證據：" + LONG},
]


class TestTiers(unittest.TestCase):
    def test_exact_claim_with_different_spacing_is_caught(self):
        ev = [{"id": "a", "claim": "永康街是位於北臺灣的著名美食街 。", "evidence": "别的证据"}]
        res = ca.audit(TRAIN, [("ev", ev)])
        self.assertEqual(res["sets"]["ev"]["flags"].get("exact_claim"), 1)
        self.assertGreater(res["exact_claim_hits_total"], 0)
        self.assertIn("not usable", res["summary"])

    def test_exact_evidence_alone_is_suspicious_not_contaminated(self):
        ev = [{"id": "b", "claim": "完全不同的论断",
               "evidence": "拉巴斯縣是美國亞利桑那州西部的一個縣，西鄰加利福尼亞州 。"}]
        res = ca.audit(TRAIN, [("ev", ev)])
        rep = res["sets"]["ev"]
        self.assertEqual(rep["flags"].get("exact_evidence"), 1)
        self.assertFalse(rep["flags"].get("exact_claim"))
        self.assertTrue(rep["verdict"].startswith("suspicious"))

    def test_clean_rows_are_clean(self):
        ev = [{"id": "c", "claim": "今天天氣晴朗適合出海。", "evidence": "海面風力三級，適合航行。"}]
        res = ca.audit(TRAIN, [("ev", ev)])
        self.assertEqual(res["sets"]["ev"]["flagged_rows"], 0)
        self.assertEqual(res["sets"]["ev"]["verdict"], "clean on all four tiers")

    def test_near_duplicate_is_a_hint_and_threshold_controls_it(self):
        # long claim (>= near_minlen) with one swapped char -> near-dup hint fires at 0.5
        claim = LONG.replace("觀光客", "遊客")
        ev = [{"id": "d", "claim": claim, "evidence": "\u65e0\u5173\u7684\u77ed\u8bc1\u636e"}]
        res = ca.audit(TRAIN, [("ev", ev)], near=0.5)
        self.assertEqual(res["sets"]["ev"]["flags"].get("near_dup_claim"), 1)
        self.assertTrue(res["sets"]["ev"]["verdict"].startswith("possible"))
        strict = ca.audit(TRAIN, [("ev", ev)], near=0.999)
        self.assertFalse(strict["sets"]["ev"]["flags"].get("near_dup_claim"))

    def test_short_text_is_skipped_not_flagged(self):
        # a 32-char boilerplate stub must NOT trip the heuristic tier (the dev2 insuff stub bug)
        stub = "{{Infobox Roman Catholic diocese"
        ev = [{"id": "s", "claim": "某教区", "evidence": stub}]
        res = ca.audit(TRAIN, [("ev", ev)], near=0.5)
        rep = res["sets"]["ev"]
        self.assertFalse(rep["flags"].get("near_dup_ev"))
        self.assertEqual(rep["flagged_rows"], 0)
        self.assertGreaterEqual(rep["near_skipped_short"], 1)
        # lowering near_minlen re-enables the heuristic on the same short text
        res2 = ca.audit(TRAIN, [("ev", ev)], near=0.0, near_minlen=1)
        self.assertIn("near_skipped_short", res2["sets"]["ev"])

    def test_samples_schema_question_answer_is_supported(self):
        ev = [{"id": "e", "question": "永康街是位於北臺灣的著名美食街。",
               "evidence": [{"id": "e0", "text": "永康街是位於臺灣台北市大安區的著名美食街。"}]}]
        res = ca.audit(TRAIN, [("ev", ev)])
        self.assertEqual(res["sets"]["ev"]["flags"].get("exact_pair"), 1)

    def test_evidence_as_list_of_dicts_is_joined(self):
        train = [{"claim": "c", "evidence": [{"id": "e0", "text": "证据一"}, {"text": "证据二"}]}]
        ev = [{"id": "f", "claim": "c2", "evidence": [{"text": "证据一 证据二"}]}]
        res = ca.audit(train, [("ev", ev)])
        self.assertEqual(res["sets"]["ev"]["flags"].get("exact_evidence"), 1)

    def test_multiple_eval_sets_are_reported_separately(self):
        sets = [("a.jsonl", [{"id": "x", "claim": "今天天氣晴朗適合出海。", "evidence": "海面風力三級。"}]),
                ("b.jsonl", [{"id": "y", "claim": "永康街是位於北臺灣的著名美食街。", "evidence": "z"}])]
        res = ca.audit(TRAIN, sets)
        self.assertEqual(res["sets"]["a.jsonl"]["flagged_rows"], 0)
        self.assertEqual(res["sets"]["b.jsonl"]["flags"].get("exact_claim"), 1)

    def test_empty_inputs_raise(self):
        with self.assertRaises(ValueError):
            ca.audit([], [("ev", [{"id": "1", "claim": "x", "evidence": "y"}])])
        with self.assertRaises(ValueError):
            ca.audit(TRAIN, [("ev", [])])


class TestCli(unittest.TestCase):
    def test_fail_on_exact_claim_gates_and_reports(self):
        train = dump(TRAIN, "train.jsonl")
        dirty = dump([{"id": "1", "claim": "永康街是位於北臺灣的著名美食街。", "evidence": "z"}], "dirty.jsonl")
        clean = dump([{"id": "2", "claim": "今天天氣晴朗適合出海。", "evidence": "海面風力三級。"}], "clean.jsonl")
        out = os.path.join(tempfile.mkdtemp(), "audit.json")
        self.assertEqual(ca.main(["--train", train, "--eval", clean, "--fail-on", "exact_claim"]), 0)
        self.assertEqual(ca.main(["--train", train, "--eval", dirty, "--fail-on", "exact_claim"]), 1)
        # report-only mode never fails the job
        self.assertEqual(ca.main(["--train", train, "--eval", dirty, "--out", out]), 0)
        with io.open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["exact_claim_hits_total"], 1)

    def test_missing_file_returns_2(self):
        self.assertEqual(ca.main(["--train", os.path.join(tempfile.mkdtemp(), "nope.jsonl"),
                                  "--eval", os.path.join(tempfile.mkdtemp(), "nope2.jsonl")]), 2)


if __name__ == "__main__":
    unittest.main()
