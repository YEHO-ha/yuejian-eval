"""Tests for tools/cfever_to_samples.py.

What matters here:
- a relation-only (sentence-level) open dataset converts into a *schema-valid* samples file that
  the workbench loader (`yuejian_eval.load`) accepts without error;
- supports/insufficient carry empty spans while refutes carries a whole-answer placeholder span
  whose text matches the slice (so the loader's Unicode-span check passes);
- evidence_ids follow the workbench rule bool(ids) == (relation != 'insufficient');
- the relation label and answer text are preserved verbatim.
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
        # the workbench loader must accept it (this is the actual gap being closed)
        loaded = yje.load(out)
        self.assertEqual(set(loaded), {"c1", "c2", "c3"})

    def test_relation_span_and_citation_rules(self):
        d, src = dump(ROWS)
        out = os.path.join(d, "samples.jsonl")
        cv.convert(src, out)
        loaded = yje.load(out)
        for key, row in loaded.items():
            ref = row["reference"]
            rel = ref["relation"]
            self.assertEqual(bool(ref["spans"]), rel == "refutes")          # loader invariant
            self.assertEqual(bool(ref["evidence_ids"]), rel != "insufficient")
            self.assertEqual(row["answer"], next(r["claim"] for r in ROWS if r["id"] == key))
            for s in ref["spans"]:
                self.assertEqual(row["answer"][s["start"]:s["end"]], s["text"])

    def test_bad_label_raises(self):
        with self.assertRaises(ValueError):
            cv.convert_one({"id": "x", "evidence": "e", "claim": "c", "expected": "maybe"})


if __name__ == "__main__":
    unittest.main()
