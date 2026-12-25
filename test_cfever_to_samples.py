"""Tests for tools/cfever_to_samples.py (honest relation-only schema, post-P0 fix).

What matters here:
- a relation-only (sentence-level) open dataset converts into a *schema-valid* samples file that
  `yuejian_eval.load` accepts, WITHOUT fabricating spans or evidence selections;
- reference.spans / evidence_ids are **null = unknown** (not a whole-sentence placeholder, not []),
  for every relation including refutes and supports;
- provided_evidence_ids preserves the actual input evidence ids (known), distinct from the unknown gold;
- relation metrics still compute normally, while span/citation metrics report NA (denominator 0),
  and normal_fpr is NA (no known-span supports);
- a *known* empty span list [] is still scored as known-empty (distinct from null unknown).
"""
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, HERE)

import cfever_to_samples as cv  # noqa: E402
import yuejian_eval as yje  # noqa: E402


ROWS = [
    {"id": "c1", "group_id": "g1", "evidence": "巴哈歐拉是巴哈伊信仰創始人。",
     "claim": "巴哈歐拉是巴哈伊信仰創始人。", "expected": "supports"},
    {"id": "c2", "group_id": "g1", "evidence": "他在1817年出生。",
     "claim": "他在1819年出生。", "expected": "refutes"},
    {"id": "c3", "group_id": "g2", "evidence": "某條證據。",
     "claim": "某個說法。", "expected": "insufficient"},
]


def dump(rows):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "cfever.jsonl")
    with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return d, p


class TestCfeverToSamples(unittest.TestCase):
    def test_convert_is_schema_valid(self):
        d, src = dump(ROWS)
        out = os.path.join(d, "samples.jsonl")
        self.assertEqual(cv.convert(src, out), 3)
        loaded = yje.load(out)  # must accept relation-only references
        self.assertEqual(set(loaded), {"c1", "c2", "c3"})

    def test_unknown_truth_is_null_not_placeholder(self):
        d, src = dump(ROWS)
        out = os.path.join(d, "samples.jsonl")
        cv.convert(src, out)
        loaded = yje.load(out)
        for key, row in loaded.items():
            ref = row["reference"]
            # NO fabricated span / evidence selection for ANY relation (incl. refutes & supports)
            self.assertIsNone(ref["spans"])
            self.assertIsNone(ref["evidence_ids"])
            self.assertEqual(ref["span_status"], "unknown")
            self.assertEqual(ref["evidence_status"], "unknown")
            self.assertTrue(row["relation_only"])
            # actual input evidence is preserved and its ids are reported as *provided*
            self.assertEqual([e["id"] for e in row["evidence"]], ["e0"])
            self.assertEqual(row["provided_evidence_ids"], ["e0"])
            # relation label + answer preserved verbatim
            self.assertEqual(ref["relation"], next(r["expected"] for r in ROWS if r["id"] == key))
            self.assertEqual(row["answer"], next(r["claim"] for r in ROWS if r["id"] == key))

    def test_relation_metrics_scored_span_metrics_na(self):
        d, src = dump(ROWS)
        out = os.path.join(d, "samples.jsonl")
        cv.convert(src, out)
        loaded = yje.load(out)
        # model predicts the correct relation for all three, with empty output spans/citations
        preds = {k: {"status": "completed", "relation": row["reference"]["relation"],
                     "evidence_ids": [], "spans": []} for k, row in loaded.items()}
        res = yje.evaluate(loaded, preds)
        self.assertEqual(res["scored"], 3)              # relation truth is fully scored
        self.assertAlmostEqual(res["macro_f1"], 1.0)    # perfectly correct relations
        self.assertIsNone(res["char_f1"])               # span truth unknown -> NA, not 0
        self.assertEqual(res["char_scored"], 0)
        self.assertEqual(res["span_unknown"], 3)
        self.assertIsNone(res["normal_fpr"])            # no known-span supports -> NA
        for item in res["items"].values():
            self.assertIsNone(item["span_ok"])          # unknown, not False
            self.assertIsNone(item["citation_ok"])      # unknown, not False
            self.assertTrue(item["relation_ok"])

    def test_known_empty_spans_are_scored(self):
        # a reference with a *known* empty span list [] is known-empty (scored), distinct from null
        sample = {"id": "s1", "group_id": "g", "lang": "zh", "question": "q", "answer": "abc",
                  "evidence": [{"id": "e0", "text": "abc"}],
                  "reference": {"relation": "supports", "evidence_ids": ["e0"], "spans": []}}
        samples = {"s1": sample}
        preds = {"s1": {"status": "completed", "relation": "supports", "evidence_ids": ["e0"], "spans": []}}
        res = yje.evaluate(samples, preds)
        self.assertEqual(res["span_unknown"], 0)
        self.assertEqual(res["char_scored"], 1)         # known span participates in denominator
        self.assertEqual(res["normal_fpr"], 0.0)        # known-span supports, no false alarm
        self.assertTrue(res["items"]["s1"]["span_ok"])

    def test_relation_only_reference_rejects_fabricated_span(self):
        # relation_only flag + a non-null span should be rejected (no pseudo-label admission)
        bad = {"id": "x", "group_id": "g", "lang": "zh", "question": "q", "answer": "abc",
               "evidence": [{"id": "e0", "text": "abc"}],
               "relation_only": True,
               "reference": {"relation": "refutes", "evidence_ids": None,
                             "spans": [{"start": 0, "end": 3, "text": "abc"}]}}
        d = tempfile.mkdtemp()
        p = os.path.join(d, "bad.jsonl")
        with io.open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(bad) + "\n")
        with self.assertRaises(ValueError):
            yje.load(p)

    def test_bad_label_raises(self):
        with self.assertRaises(ValueError):
            cv.convert_one({"id": "x", "evidence": "e", "claim": "c", "expected": "maybe"})

    def test_render_and_export_handle_unknown_truth(self):
        # Studio HTML + md export must not crash on null span/evidence truth and must show NA / 未知
        d, src = dump(ROWS)
        out = os.path.join(d, "samples.jsonl")
        cv.convert(src, out)
        loaded = yje.load(out)
        preds = {k: {"status": "completed", "relation": row["reference"]["relation"],
                     "evidence_ids": [], "spans": []} for k, row in loaded.items()}
        res = yje.evaluate(loaded, preds)
        html = yje.render(res, loaded, preds, include_text=True)
        self.assertIn("证据引用未知", html)          # unknown citation surfaced, not empty ""
        md = yje.export_report(res, "md")
        self.assertIn("| char_f1 | None |", md)        # span metric NA, not 0
        self.assertIn("| macro_f1 | 1.0 |", md)        # relation metric still reported


if __name__ == "__main__":
    unittest.main()
