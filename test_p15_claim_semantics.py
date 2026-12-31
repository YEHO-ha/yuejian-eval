# -*- coding: utf-8 -*-
"""P15 claim semantics: no numeric-absence refutation, no overlap-as-support."""
import os
import tempfile
import unittest

from agent import claim_verify
from agent.claim_semantics import compare_semantics, extract_semantics


class ClaimSemanticsTest(unittest.TestCase):
    def test_explicit_numeric_conflict_is_refute(self):
        r = compare_semantics("该市2023年地区生产总值同比增长6.8%。",
                              "统计公报显示，该市2023年地区生产总值同比增长9.9%。")
        self.assertEqual(r["relation"], "refutes")
        self.assertTrue(any(x["field"] == "quantity" for x in r["conflicts"]))
        self.assertTrue(r["doubt_spans"])

    def test_number_absent_from_unrelated_evidence_is_insufficient(self):
        r = compare_semantics("某公司2023年营收增长6.8%。", "该公司宣布进入新能源市场。")
        self.assertEqual(r["relation"], "insufficient")
        self.assertIn("NUMBER_NOT_IN_EVIDENCE", r["reason_codes"])
        self.assertEqual(r["review_status"], "pending_verification")

    def test_high_lexical_overlap_without_semantics_is_not_support(self):
        r = compare_semantics("某公司2023年营收增长10%。", "某公司宣布2023年进入新能源市场。")
        self.assertEqual(r["relation"], "insufficient")
        self.assertNotEqual(r["relation"], "supports")

    def test_exact_proposition_is_support(self):
        r = compare_semantics("某公司2023年营收增长10%。", "某公司2023年营收增长10%。")
        self.assertEqual(r["relation"], "supports")

    def test_semantics_fields_have_offsets(self):
        s = extract_semantics("该市2023年地区生产总值同比增长6.8%。")
        self.assertTrue(s["time"])
        self.assertTrue(s["numbers"])
        self.assertIn("2023", s["text"][s["time"]["start"]:s["time"]["end"]])

    def test_heuristic_has_no_calibrated_confidence(self):
        r = claim_verify.run_single(claim="某公司2023年营收增长10%。",
                                    evidence="某公司2023年营收增长10%。")
        c = r["claims"][0]
        self.assertIsNone(c["confidence"])
        self.assertEqual(c["score_type"], "HEURISTIC_UNCALIBRATED")
        self.assertEqual(c["actual_method"], "RULE_HEURISTIC")
        self.assertEqual(r["layer_methods"]["claim_verdict"], "RULE_HEURISTIC")

    def test_missing_model_falls_back_and_is_not_real_model(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        r = claim_verify.run_single(claim="某公司2023年营收增长10%。",
                                    evidence="某公司2023年营收增长10%。",
                                    model_dir=os.path.join(tmp.name, "does-not-exist"))
        c = r["claims"][0]
        self.assertEqual(c["actual_method"], "RULE_HEURISTIC_FALLBACK")
        self.assertEqual(c["model_status"], "FAILED")
        self.assertNotEqual(r["layers"]["actual_claim_level"], "REAL_MODEL")
        self.assertEqual(r["layer_methods"]["claim_extraction"], "RULE_HEURISTIC")

    def test_batch_has_separate_layers(self):
        batch = claim_verify.evaluate_batch([
            {"id": "1", "answer": "该市2023年增长6.8%。", "evidence": "该市2023年增长6.8%。"},
        ])
        self.assertEqual(batch["layers"]["answer_level"], "NOT_PROVIDED")
        self.assertEqual(batch["layers"]["actual_claim_level"], "RULE_HEURISTIC")
        self.assertEqual(batch["layer_methods"]["claim_verdict"], "RULE_HEURISTIC")
        self.assertEqual(batch["layer_methods"]["character_level"] if "character_level" in batch["layer_methods"] else "doubt_spans_only", "doubt_spans_only")


if __name__ == "__main__":
    unittest.main()
