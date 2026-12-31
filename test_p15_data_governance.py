# -*- coding: utf-8 -*-
"""P15 data governance: full issue counts, pagination, row locators and MinHash/LSH scan."""
import hashlib
import json
import os
import tempfile
import unittest

from agent import data_diagnostics


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class DataGovernanceP15Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old = os.environ.get("YJ_WORKSPACE")
        os.environ["YJ_WORKSPACE"] = os.path.join(self.tmp.name, "ws")
        self.addCleanup(self._restore)

    def _restore(self):
        if self.old is None:
            os.environ.pop("YJ_WORKSPACE", None)
        else:
            os.environ["YJ_WORKSPACE"] = self.old

    def _rows(self, n_groups=260):
        rows = []
        for i in range(n_groups):
            for j in range(2):
                rows.append({"id": "id-%d-%d" % (i, j), "claim": "重复声明 %d" % i,
                             "evidence": "完全相同的证据内容 %d" % i, "gold": "supports"})
        return rows

    def test_more_than_200_issues_are_paginated_not_truncated(self):
        path = os.path.join(self.tmp.name, "many.jsonl")
        write_jsonl(path, self._rows())
        before = hashlib.sha256(open(path, "rb").read()).hexdigest()
        report = data_diagnostics.diagnose_dataset(path, dataset_id="many", scan_mode="quick",
                                                    review_page_size=40)
        after = hashlib.sha256(open(path, "rb").read()).hexdigest()
        self.assertEqual(before, after)
        queue = report["review_queue"]
        self.assertGreater(queue["total"], 200)
        self.assertEqual(len(queue["items"]), 40)
        self.assertTrue(queue["has_more"])
        self.assertGreater(queue["issue_stats"].get("DUPLICATE_CONTENT", 0), 200)
        self.assertEqual(queue["page"], 1)
        self.assertEqual(queue["page_size"], 40)

    def test_duplicate_id_locator_has_row_index_and_occurrence(self):
        path = os.path.join(self.tmp.name, "dup.jsonl")
        write_jsonl(path, [{"id": "same", "claim": "a", "evidence": "e", "gold": "supports"},
                           {"id": "same", "claim": "b", "evidence": "e2", "gold": "refutes"}])
        report = data_diagnostics.diagnose_dataset(path, dataset_id="dup")
        items = [x for x in report["review_queue"]["items"] if x["issue_code"] == "DUPLICATE_ID"]
        self.assertTrue(items)
        item = items[0]
        self.assertEqual(item["row_indexes"], [0, 1])
        self.assertEqual(item["original_ids"], ["same", "same"])
        self.assertEqual(item["occurrences"], [0, 1])
        self.assertTrue(item["stable_record_ids"])

    def test_deep_scan_reports_minhash_lsh_meta(self):
        path = os.path.join(self.tmp.name, "near.jsonl")
        rows = [{"id": "a", "claim": "某公司2023年营业收入同比增长百分之十", "evidence": "证据文本" * 20, "gold": "supports"},
                {"id": "b", "claim": "某公司2023年营业收入同比增长百分之十", "evidence": "证据文本" * 20, "gold": "supports"},
                {"id": "c", "claim": "完全不同的声明", "evidence": "另一段完全不同的证据" * 20, "gold": "refutes"}]
        write_jsonl(path, rows)
        report = data_diagnostics.diagnose_dataset(path, dataset_id="near", scan_mode="deep", max_rows=100)
        scan = report["audit"]["scan"]
        self.assertEqual(scan["mode"], "deep")
        self.assertIn("candidate_pairs_generated", scan)
        self.assertIn("candidate_pairs_compared", scan)
        self.assertIn("coverage", scan)
        self.assertGreaterEqual(scan["matches"], 1)


if __name__ == "__main__":
    unittest.main()
