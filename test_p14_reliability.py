# -*- coding: utf-8 -*-
"""P14 reliability: claim extraction offsets, qualifiers, three states and layers."""
import json
import os
import tempfile
import unittest

from agent import claim_extract, claim_verify, qualifier, reliability_eval


class ReliabilityTest(unittest.TestCase):
    def test_claim_offsets_are_exact(self):
        text = "近日，记者走访了多个地区了解情况。据当地统计部门通报，该市2023年地区生产总值同比增长6.8%。有分析人士认为，未来仍面临一定挑战。"
        claims = claim_extract.extract_claims(text)
        self.assertTrue(claims)
        for c in claims:
            self.assertTrue(c["offset_ok"])
            self.assertEqual(text[c["claim_start"]:c["claim_end"]], c["claim"])

    def test_qualifier_does_not_match_dang_in_dangdi(self):
        report = qualifier.analyze("据当地统计部门通报，该市2023年同比增长6.8%")
        self.assertNotIn("condition", report["types"])
        self.assertIn("time", report["types"])
        self.assertIn("quantity", report["types"])

    def test_support_and_numeric_refute(self):
        r1 = claim_verify.run_single(answer="该市2023年地区生产总值同比增长6.8%。",
                                     evidence="统计公报显示，该市2023年地区生产总值同比增长6.8%。")
        self.assertEqual(r1["claims"][0]["verdict"], "supports")
        r2 = claim_verify.run_single(answer="该市2023年地区生产总值同比增长6.8%。",
                                     evidence="统计公报显示，该市2023年地区生产总值同比增长9.9%。")
        self.assertEqual(r2["claims"][0]["verdict"], "refutes")
        self.assertTrue(r2["claims"][0]["doubt_spans"])

    def test_batch_and_layers(self):
        batch = claim_verify.evaluate_batch([
            {"id": "1", "answer": "该市2023年增长6.8%。", "evidence": "该市2023年增长6.8%。"},
            {"id": "2", "answer": "该市2023年增长6.8%。", "evidence": "该市2023年增长9.9%。"},
        ])
        self.assertEqual(batch["n_rows"], 2)
        self.assertEqual(batch["offset_integrity"], 1.0)
        self.assertEqual(batch["layers"]["answer_level"], "NOT_PROVIDED")
        self.assertEqual(batch["layers"]["claim_level"], "EXPERIMENTAL_HEURISTIC")

    def test_answer_level_is_separate_from_claim_level(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        run = os.path.join(tmp.name, "run")
        os.makedirs(run)
        with open(os.path.join(run, "run.json"), "w", encoding="utf-8") as fh:
            json.dump({"run_id": "r", "model": {"name": "M"}, "dataset": "d", "kind": "classification"}, fh)
        with open(os.path.join(run, "predictions.jsonl"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": "1", "gold": "supports", "prediction": "supports"}) + "\n")
        report = reliability_eval.build_report(run_dir=run)
        self.assertEqual(report["answer_level"]["status"], "COMPLETED")
        self.assertEqual(report["claim_level"]["status"], "NOT_PROVIDED")
        self.assertEqual(reliability_eval.evaluate_claim(run)["layer"], "answer_level")

    def test_heuristic_is_labelled_experimental(self):
        r = claim_verify.run_single(claim="某公司2023年营收增长10%。", evidence="某公司2023年营收增长10%。")
        self.assertTrue(r["claims"][0]["experimental"])
        self.assertEqual(r["claims"][0]["method"], "EXPERIMENTAL_HEURISTIC")


if __name__ == "__main__":
    unittest.main()
