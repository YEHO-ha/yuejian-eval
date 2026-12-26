"""Tests for tools/split_provenance_audit.py.

What matters here: 0 text overlap is NOT enough -- an eval set drawn from the SAME source family as
training is still in-domain and must be flagged; constructed (natural_gold=false) labels are not natural
gold; a file with no metadata is honestly "unknown", not "clean"; and '?' / 'unknown' markers are not a
real source family. The r513/r514 Cantonese audit is the motivating failure this guards against.
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))

import split_provenance_audit as sp  # noqa: E402


def dump(rows, name):
    d = tempfile.mkdtemp()
    path = os.path.join(d, name)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path


TRAIN = [
    {"claim": "訓練條目一", "evidence": "證據一", "source_family": "N03", "natural_gold": False},
    {"claim": "訓練條目二", "evidence": "證據二", "source_family": "N03", "natural_gold": False},
]


class TestVerdicts(unittest.TestCase):
    def test_same_source_family_is_in_domain_even_with_zero_text_overlap(self):
        ev = [{"claim": "完全沒重疊的新句子", "evidence": "無關證據", "source_family": "N03"}]
        res = sp.audit([("ev", ev)], TRAIN)
        rep = res["sets"]["ev"]
        self.assertEqual(rep["source_in_train"], ["N03"])
        self.assertTrue(rep["verdict"].startswith("in-domain risk"))
        self.assertIn("ev", res["in_domain_sets"])
        self.assertIn("in-domain risk", res["summary"])

    def test_different_source_family_is_not_flagged(self):
        ev = [{"claim": "完全沒重疊的新句子", "evidence": "無關證據", "source_family": "CFEVER"}]
        res = sp.audit([("ev", ev)], TRAIN)
        rep = res["sets"]["ev"]
        self.assertEqual(rep["source_in_train"], [])
        self.assertTrue(rep["verdict"].startswith("no declared source-family overlap"))

    def test_constructed_labels_flagged_when_no_train(self):
        ev = [{"claim": "a", "natural_gold": False}, {"claim": "b", "natural_gold": False}]
        res = sp.audit([("ev", ev)])
        self.assertEqual(res["sets"]["ev"]["natural_gold_true_frac"], 0.0)
        self.assertTrue(res["sets"]["ev"]["verdict"].startswith("constructed"))

    def test_natural_gold_true_is_not_constructed(self):
        ev = [{"claim": "a", "natural_gold": True}, {"claim": "b", "natural_gold": True}]
        res = sp.audit([("ev", ev)])
        self.assertEqual(res["sets"]["ev"]["natural_gold_true_frac"], 1.0)
        self.assertFalse(res["sets"]["ev"]["verdict"].startswith("constructed"))

    def test_no_metadata_is_unknown_not_clean(self):
        ev = [{"claim": "x", "evidence": "y"}]
        res = sp.audit([("ev", ev)])
        self.assertFalse(res["sets"]["ev"]["has_metadata"])
        self.assertTrue(res["sets"]["ev"]["verdict"].startswith("provenance unknown"))

    def test_question_mark_source_is_treated_as_unknown(self):
        ev = [{"claim": "x", "source_family": "?"}]
        res = sp.audit([("ev", ev)], TRAIN)
        self.assertEqual(res["sets"]["ev"]["source_in_train"], [])
        self.assertFalse(res["sets"]["ev"]["has_metadata"])

    def test_multiple_sets_reported_separately(self):
        a = [{"claim": "a", "source_family": "N03"}]
        b = [{"claim": "b", "source_family": "OTHER"}]
        res = sp.audit([("a.jsonl", a), ("b.jsonl", b)], TRAIN)
        self.assertEqual(res["sets"]["a.jsonl"]["source_in_train"], ["N03"])
        self.assertEqual(res["sets"]["b.jsonl"]["source_in_train"], [])
        self.assertEqual(res["in_domain_sets"], ["a.jsonl"])

    def test_unique_claim_count_dedups_whitespace(self):
        ev = [{"claim": "同 一 句", "source_family": "N03"}, {"claim": "同一句", "source_family": "N03"}]
        res = sp.audit([("ev", ev)], TRAIN)
        self.assertEqual(res["sets"]["ev"]["n"], 2)
        self.assertEqual(res["sets"]["ev"]["unique_claim"], 1)

    def test_empty_inputs_raise(self):
        with self.assertRaises(ValueError):
            sp.audit([])
        with self.assertRaises(ValueError):
            sp.audit([("ev", [])])


class TestCli(unittest.TestCase):
    def test_fail_on_source_match_gates(self):
        train = dump(TRAIN, "train.jsonl")
        same = dump([{"claim": "z", "source_family": "N03"}], "same.jsonl")
        diff = dump([{"claim": "z", "source_family": "CFEVER"}], "diff.jsonl")
        out = os.path.join(tempfile.mkdtemp(), "p.json")
        self.assertEqual(sp.main(["--train", train, "--eval", diff, "--fail-on-source-match"]), 0)
        self.assertEqual(sp.main(["--train", train, "--eval", same, "--fail-on-source-match"]), 1)
        # report-only never fails
        self.assertEqual(sp.main(["--train", train, "--eval", same, "--out", out]), 0)
        with io.open(out, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["in_domain_sets"], ["same.jsonl"])

    def test_missing_file_returns_2(self):
        missing = os.path.join(tempfile.mkdtemp(), "nope.jsonl")
        self.assertEqual(sp.main(["--eval", missing]), 2)


if __name__ == "__main__":
    unittest.main()
