import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from span_backend import (char_span_prf, merge_token_predictions, validate_spans)  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


class MergeTokensTest(unittest.TestCase):
    def test_merges_contiguous_hits(self):
        # answer "abcdef", tokens covering positions after 10 chars of prompt
        ans = "abcdef"
        offsets = [(10, 11), (11, 12), (12, 13), (13, 14), (14, 15), (15, 16)]
        preds = [0, 1, 1, 0, 1, 0]
        probs = [[.9, .1], [.2, .8], [.3, .7], [.8, .2], [.4, .6], [.9, .1]]
        spans = merge_token_predictions(offsets, preds, probs, len(ans), 10)
        self.assertEqual([(s["start"], s["end"]) for s in spans], [(1, 3), (4, 5)])
        self.assertAlmostEqual(spans[0]["prob"], .7, places=4)

    def test_gap_breaks_span(self):
        offsets = [(0, 1), (1, 2), (3, 4)]  # gap of 1 char (index 2) -> merged? start 3 <= 2+1 -> merged
        spans = merge_token_predictions(offsets, [1, 1, 1], [[0, 1]] * 3, 10, 0)
        self.assertEqual(len(spans), 1)
        offsets2 = [(0, 1), (4, 5)]
        spans2 = merge_token_predictions(offsets2, [1, 1], [[0, 1], [0, 1]], 10, 0)
        self.assertEqual([(s["start"], s["end"]) for s in spans2], [(0, 1), (4, 5)])

    def test_clips_to_answer_length(self):
        spans = merge_token_predictions([(0, 3)], [1], [[0, 1]], 2, 0)
        self.assertEqual([(s["start"], s["end"]) for s in spans], [(0, 2)])

    def test_astral_characters_codepoints(self):
        ans = "a😀b"          # len is 3 code points in Python
        offsets = [(0, 1), (1, 2), (2, 3)]
        spans = merge_token_predictions(offsets, [1, 1, 1], [[0, 1]] * 3, len(ans), 0)
        self.assertEqual(len(spans), 1)
        s, e = spans[0]["start"], spans[0]["end"]
        self.assertEqual(ans[s:e], "a😀b")
        self.assertEqual(e, 3)


class ValidateSpansTest(unittest.TestCase):
    def test_valid(self):
        ok, probs = validate_spans("abcdef", [{"start": 1, "end": 3, "text": "bc"}])
        self.assertTrue(ok, probs)

    def test_text_mismatch(self):
        ok, probs = validate_spans("abcdef", [{"start": 1, "end": 3, "text": "bd"}])
        self.assertFalse(ok)
        self.assertTrue(any("mismatch" in p for p in probs))

    def test_out_of_range(self):
        ok, probs = validate_spans("abc", [{"start": 2, "end": 9}])
        self.assertFalse(ok)
        self.assertTrue(any("out of range" in p for p in probs))

    def test_overlapping(self):
        ok, probs = validate_spans("abcdef", [{"start": 0, "end": 3}, {"start": 2, "end": 5}])
        self.assertFalse(ok)
        self.assertTrue(any("overlap" in p for p in probs))

    def test_astral_span_text(self):
        ans = "x😀y"
        ok, probs = validate_spans(ans, [{"start": 1, "end": 2, "text": "😀"}])
        self.assertTrue(ok, probs)


class CharPRFTest(unittest.TestCase):
    def test_fixed_denominator_unknown_and_failed(self):
        rows = [{"id": "a", "answer": "0123456789", "gold_spans": [[2, 5]], "source": "s1"},
                {"id": "b", "answer": "0123456789", "gold_spans": [[2, 5]], "source": "s1"},
                {"id": "c", "answer": "0123456789", "gold_spans": [[2, 5]], "source": "s2"}]
        preds = {"a": {"status": "completed", "spans": [{"start": 2, "end": 5}]},
                 "b": {"status": "failed", "spans": []}}   # c unknown
        out = char_span_prf(rows, preds)
        self.assertEqual(out["n_rows"], 3)
        self.assertEqual(out["unknown"], 1)
        self.assertEqual(out["failed"], 1)
        self.assertEqual(out["char_tp"], 3)
        self.assertEqual(out["char_fn"], 6)
        self.assertEqual(out["precision"], 1.0)
        self.assertAlmostEqual(out["recall"], 3 / 9, places=4)

    def test_text_mismatch_prediction_counts_as_failed(self):
        rows = [{"id": "a", "answer": "abcdef", "gold_spans": [[0, 2]], "source": "s"}]
        preds = {"a": {"status": "completed", "spans": [{"start": 0, "end": 2, "text": "zz"}]}}
        out = char_span_prf(rows, preds)
        self.assertEqual(out["failed"], 1)
        self.assertEqual(out["recall"], 0.0)

    def test_false_positive_on_clean_row(self):
        rows = [{"id": "a", "answer": "abcdef", "gold_spans": [], "source": "clean"}]
        preds = {"a": {"status": "completed", "spans": [{"start": 1, "end": 3}]}}
        out = char_span_prf(rows, preds)
        self.assertEqual(out["char_fp"], 2)
        self.assertEqual(out["precision"], 0.0)

    def test_shipped_sample_set_is_valid(self):
        path = os.path.join(HERE, "examples", "span_w02", "spans_w02_samples.jsonl")
        rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        self.assertGreaterEqual(len(rows), 30)
        for r in rows:
            gold = [{"start": s, "end": e} for s, e in r["gold_spans"]]
            ok, probs = validate_spans(r["answer"], gold)
            self.assertTrue(ok, (r["id"], probs))


if __name__ == "__main__":
    unittest.main()
