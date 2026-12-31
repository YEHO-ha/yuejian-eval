# -*- coding: utf-8 -*-
"""P16 regression tests for defects found during independent acceptance."""
from __future__ import annotations

import json
import os
import tempfile
import unittest

from agent.eval_alignment import align_predictions, classification_metrics_v3
from agent.claim_semantics import compare_semantics


class P16RegressionTest(unittest.TestCase):
    def test_uid_is_kept_as_canonical_id_for_governance_audit(self):
        from agent.data_diagnostics import diagnose_dataset
        path = tempfile.mktemp(suffix=".jsonl")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                for i in range(3):
                    fh.write(json.dumps({"uid": str(i), "claim": "c", "evidence": "e",
                                         "label": "supports"}, ensure_ascii=False) + "\n")
            report = diagnose_dataset(path, dataset_id="uids", scan_mode="quick")
            self.assertEqual(report["field_map"]["id"], "uid")
            self.assertEqual(report["audit"]["missing"]["id"], 0)
            self.assertEqual(report["audit"]["duplicate_id_count"], 0)
        finally:
            if os.path.exists(path):
                os.remove(path)

    def test_invalid_gold_label_is_not_scored_as_valid(self):
        ds = [{"id": "a", "claim": "a", "evidence": "a", "gold": "not-a-label"},
              {"id": "b", "claim": "b", "evidence": "b", "gold": "supports"}]
        pred = [{"id": "a", "prediction": "supports"}, {"id": "b", "prediction": "supports"}]
        metrics = classification_metrics_v3(
            align_predictions(ds, pred), labels=["supports", "refutes", "insufficient"])
        self.assertEqual(metrics["invalid_gold"], 1)
        self.assertEqual(metrics["valid_scored_rows"], 1)
        self.assertEqual(metrics["coverage"], 0.5)

    def test_entity_prefix_mismatch_blocks_lexical_overlap_support(self):
        sem = compare_semantics("A公司2023年营业收入同比增长6.8%。",
                                "B公司2023年营业收入同比增长6.8%。")
        self.assertEqual(sem["relation"], "insufficient")
        self.assertTrue(any(x.get("field") == "entity_prefix" for x in sem["scope_mismatch"]))


if __name__ == "__main__":
    unittest.main()
