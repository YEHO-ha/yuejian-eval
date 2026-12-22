"""Difficulty grading / signal screening: the tool must be honest about a grading it cannot support."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import difficulty as df  # noqa: E402

PAIRS = [
    {"id": "1", "claim": "甲公司2023年營收100億", "evidence": [{"text": "甲公司2023年營收100億，同比增長5%。"}],
     "expected": "supports", "shape": "qa_short", "source": "dev"},
    {"id": "2", "claim": "乙公司裁員", "evidence": [{"text": "今日天氣晴朗，適合外出。"}],
     "expected": "insufficient", "shape": "qa_short", "source": "dev"},
    {"id": "3", "claim": "丙計劃投資500億", "evidence": [{"text": "丙計劃投資300億用於新廠。"}],
     "expected": "refutes", "shape": "table_kv", "source": "dev"},
]


class SignalTest(unittest.TestCase):
    def test_overlap_high_when_same_text(self):
        s = df.signals(PAIRS[0])
        self.assertGreater(s["overlap"], 0.5)

    def test_missing_number_detected(self):
        s = df.signals(PAIRS[2])
        self.assertEqual(s["numbers_missing_from_evidence"], ["500"])

    def test_sentence_count_from_text_when_absent(self):
        s = df.signals(PAIRS[0])
        self.assertGreaterEqual(s["n_sentences"], 1)


class GradeTest(unittest.TestCase):
    def test_grade_without_predictions_has_no_accuracy_claim(self):
        rep = df.grade(PAIRS, tiers=2)
        self.assertEqual(rep["n"], 3)
        self.assertNotIn("monotone_decline", rep)

    def test_grade_reports_when_tiers_are_not_supported(self):
        probs = [{"id": "1", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
                 {"id": "2", "order": ["supports", "refutes", "insufficient"], "probs": [0.4, 0.35, 0.25]},
                 {"id": "3", "order": ["supports", "refutes", "insufficient"], "probs": [0.2, 0.7, 0.1]}]
        rep = df.grade(PAIRS, probs, tiers=3)
        self.assertIn("verdict", rep)
        self.assertIn("monotone_decline", rep)


class ScreenTest(unittest.TestCase):
    def test_screen_ranks_signals_and_splits_by_source(self):
        probs = [{"id": "1", "order": ["supports", "refutes", "insufficient"], "probs": [0.9, 0.05, 0.05]},
                 {"id": "2", "order": ["supports", "refutes", "insufficient"], "probs": [0.4, 0.35, 0.25]},
                 {"id": "3", "order": ["supports", "refutes", "insufficient"], "probs": [0.2, 0.7, 0.1]}]
        rep = df.screen(PAIRS, probs, split="dev")
        self.assertEqual(rep["n"], 3)
        self.assertIn("ranked", rep)
        self.assertEqual(rep["baseline_accuracy"], 0.6667)  # row 2's argmax is supports, gold is insufficient

    def test_screen_returns_zero_rows_for_unknown_split(self):
        rep = df.screen(PAIRS, [], split="nope")
        self.assertEqual(rep["n"], 0)


class SuspectsTest(unittest.TestCase):
    def test_supports_with_no_overlap_is_flagged(self):
        rows = [{"id": "x", "claim": "完全不相關的聲明內容", "evidence": [{"text": "另一段毫不相干的文字。"}],
                 "expected": "supports", "shape": "qa_short"}]
        hits = df.suspects(rows)
        self.assertEqual(len(hits), 1)
        self.assertTrue(any("shares almost no content" in r for r in hits[0]["reasons"]))

    def test_clean_row_is_not_flagged(self):
        self.assertEqual(df.suspects([PAIRS[0]]), [])


if __name__ == "__main__":
    unittest.main()
