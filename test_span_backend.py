import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from span_backend import (char_span_prf, merge_token_predictions, validate_spans,  # noqa: E402
                          answer_token_range, context_texts)

HERE = os.path.dirname(os.path.abspath(__file__))


class ContextTextsTest(unittest.TestCase):
    def test_evidence_preferred(self):
        self.assertEqual(context_texts({"evidence": [{"text": "e1"}, "e2"]}), ["e1", "e2"])

    def test_context_used_when_no_evidence(self):
        # RAGTruth-style: passages under "context" must not be silently dropped
        s = {"context": [{"text": "passage A"}, "passage B"]}
        self.assertEqual(context_texts(s), ["passage A", "passage B"])

    def test_context_string_wrapped(self):
        self.assertEqual(context_texts({"context": "only one"}), ["only one"])

    def test_empty_evidence_falls_back_to_context(self):
        self.assertEqual(context_texts({"evidence": [], "context": ["ctx"]}), ["ctx"])

    def test_none_gives_empty_passage(self):
        self.assertEqual(context_texts({"answer": "x"}), [""])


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


class AnswerTokenRangeTest(unittest.TestCase):
    """W02: exact answer-token location via sequence_ids (replaces the prompt-length heuristic)."""

    def test_basic_specials_and_pair(self):
        # tokens: [CLS] p p [SEP] a a [SEP]  -> seq [None,0,0,None,1,1,None]
        seqids = [None, 0, 0, None, 1, 1, None]
        offsets = [(0, 0), (0, 3), (4, 8), (0, 0), (0, 2), (2, 5), (0, 0)]
        r = answer_token_range(seqids, offsets, len("world!x"[:5]))  # answer_len=5
        self.assertIsNotNone(r)
        self.assertEqual((r["i0"], r["i1"]), (4, 6))
        self.assertEqual(r["answer_offset"], 0)
        self.assertEqual(r["coverage_end"], 5)
        self.assertFalse(r["truncated"])

    def test_leading_whitespace_offsets_are_answer_relative(self):
        # answer "  hi": tokenizer trimmed leading spaces, first answer token offset starts at 2.
        ans = "  hi"
        seqids = [0, 0, None, 1, 1]
        offsets = [(0, 4), (5, 9), (0, 0), (2, 3), (3, 4)]
        r = answer_token_range(seqids, offsets, len(ans))
        self.assertEqual(r["answer_offset"], 0)        # must NOT subtract first-token start
        self.assertEqual(r["coverage_end"], 4)
        # merging with answer_offset 0 keeps the span on "hi", not shifted to the leading spaces
        spans = merge_token_predictions(offsets[3:5], [1, 1], [[0, 1], [0, 1]], len(ans), r["answer_offset"])
        self.assertEqual([(s["start"], s["end"]) for s in spans], [(2, 4)])
        self.assertEqual(ans[spans[0]["start"]:spans[0]["end"]], "hi")

    def test_partial_coverage_flagged(self):
        ans = "0123456789"  # len 10, only first 7 chars have tokens
        seqids = [0, None, 1, 1]
        offsets = [(0, 5), (0, 0), (0, 4), (4, 7)]
        r = answer_token_range(seqids, offsets, len(ans))
        self.assertEqual(r["coverage_end"], 7)
        self.assertTrue(r["truncated"])

    def test_combined_offset_space_detected(self):
        ans = "abcdef"       # len 6; offsets accidentally in combined space (prompt len 10)
        seqids = [0, None, 1, 1]
        offsets = [(0, 10), (0, 0), (10, 13), (13, 16)]
        r = answer_token_range(seqids, offsets, len(ans))
        self.assertEqual(r["answer_offset"], 10)
        self.assertEqual(r["coverage_end"], 6)
        self.assertFalse(r["truncated"])

    def test_no_answer_tokens(self):
        self.assertIsNone(answer_token_range([0, 0, None], [(0, 2), (2, 5), (0, 0)], 3))


class PartialInPRFTest(unittest.TestCase):
    def test_partial_counted_and_scored(self):
        rows = [{"id": "a", "answer": "0123456789", "gold_spans": [[0, 4]], "source": "s"}]
        preds = {"a": {"status": "partial", "spans": [{"start": 0, "end": 4}]}}
        out = char_span_prf(rows, preds)
        self.assertEqual(out["partial"], 1)
        self.assertEqual(out["failed"], 0)
        self.assertEqual(out["char_tp"], 4)


class W02GoldSemanticsTest(unittest.TestCase):
    """W02: null/missing gold_spans is UNKNOWN (not a clean row); [] is explicitly clean."""

    def test_gold_null_is_unknown_not_clean(self):
        rows = [{"id": "a", "answer": "abcdef", "gold_spans": None, "source": "s"},
                {"id": "b", "answer": "abcdef", "gold_spans": [], "source": "s"}]
        preds = {"a": {"status": "completed", "spans": [{"start": 0, "end": 2}]},
                 "b": {"status": "completed", "spans": []}}
        out = char_span_prf(rows, preds)
        self.assertEqual(out["gold_unknown"], 1)
        self.assertEqual(out["clean_rows"], 1)        # only b (explicit [])
        self.assertEqual(out["clean_scored"], 1)
        self.assertEqual(out["char_fp"], 0)           # a's prediction must NOT become a false positive

    def test_missing_goldspans_key_is_unknown(self):
        out = char_span_prf([{"id": "a", "answer": "abc"}],
                            {"a": {"status": "completed", "spans": []}})
        self.assertEqual(out["gold_unknown"], 1)
        self.assertEqual(out["n_rows"], 1)


class W02CleanFPRDenominatorTest(unittest.TestCase):
    """W02: failed/unknown clean rows must not dilute the clean-row false-alarm rate."""

    def test_clean_fpr_denominator_excludes_failed(self):
        rows = [{"id": "a", "answer": "abcdef", "gold_spans": [], "source": "c"},
                {"id": "b", "answer": "abcdef", "gold_spans": [], "source": "c"}]
        preds = {"a": {"status": "completed", "spans": [{"start": 0, "end": 1}]},
                 "b": {"status": "failed", "spans": []}}
        out = char_span_prf(rows, preds)
        self.assertEqual(out["clean_rows"], 2)
        self.assertEqual(out["clean_scored"], 1)          # only a was scored
        self.assertEqual(out["clean_false_alarm_rows"], 1)
        self.assertEqual(out["clean_false_alarm_rate"], 1.0)   # 1/1, not 1/2

    def test_partial_clean_row_eligible_for_fpr(self):
        out = char_span_prf([{"id": "a", "answer": "abcdef", "gold_spans": [], "source": "c"}],
                            {"a": {"status": "partial", "spans": [{"start": 0, "end": 1}]}})
        self.assertEqual(out["clean_scored"], 1)
        self.assertEqual(out["clean_false_alarm_rate"], 1.0)


class W02LoadPredsDupTest(unittest.TestCase):
    """W02: duplicate prediction ids must be rejected, not silently overwritten."""

    def test_duplicate_id_raises(self):
        import tempfile
        from span_backend import load_preds
        p = os.path.join(tempfile.mkdtemp(), "p.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            f.write('{"id":"x","spans":[]}\n{"id":"x","spans":[]}\n')
        with self.assertRaises(ValueError):
            load_preds(p)

    def test_unique_ok(self):
        import tempfile
        from span_backend import load_preds
        p = os.path.join(tempfile.mkdtemp(), "p.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            f.write('{"id":"x","spans":[]}\n{"id":"y","spans":[]}\n')
        self.assertEqual(set(load_preds(p)), {"x", "y"})

    def test_utf8_bom_tolerated(self):
        import tempfile
        from span_backend import load_preds
        p = os.path.join(tempfile.mkdtemp(), "p.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            f.write('\ufeff{"id":"x","spans":[]}\n')   # UTF-8 BOM prefix
        self.assertEqual(set(load_preds(p)), {"x"})


if __name__ == "__main__":
    unittest.main()
