# -*- coding: utf-8 -*-
"""P14 data governance: row-id findings, review ledger, version diff."""
import json
import os
import tempfile
import unittest

from agent import data_diagnostics, data_versions, p14_workspace, review_store


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class DataGovernanceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self._old = os.environ.get("YJ_WORKSPACE")
        os.environ["YJ_WORKSPACE"] = os.path.join(self.tmp.name, "ws")
        self.rows = [
            {"id": "1", "claim": "重复的声明内容", "evidence": "证据内容足够长一些用于近似检查", "gold": "supports"},
            {"id": "1", "claim": "重复的声明内容", "evidence": "证据内容足够长一些用于近似检查", "gold": "supports"},
            {"id": "2", "claim": "另一个声明", "evidence": "", "gold": "refutes"},
            {"id": "3", "claim": "同文不同标", "evidence": "同一段证据", "gold": "supports"},
            {"id": "4", "claim": "同文不同标", "evidence": "同一段证据", "gold": "refutes"},
        ]
        self.data = os.path.join(self.tmp.name, "d.jsonl")
        write_jsonl(self.data, self.rows)
        self.old = os.path.join(self.tmp.name, "old.jsonl")
        write_jsonl(self.old, self.rows[:3])

    def tearDown(self):
        if self._old is None:
            os.environ.pop("YJ_WORKSPACE", None)
        else:
            os.environ["YJ_WORKSPACE"] = self._old

    def test_every_issue_has_row_ids_and_schema_stays_v1(self):
        report = data_diagnostics.diagnose_dataset(self.data, dataset_id="d1",
                                                   version_root=p14_workspace.versions_root(),
                                                   review_root=p14_workspace.review_root())
        self.assertEqual(report["schema"], "yuejian.data_diagnostics.v1")
        self.assertEqual(report["diagnostics_version"], "2.0")
        codes = {x["issue_code"] for x in report["review_queue"]["items"]}
        self.assertIn("DUPLICATE_ID", codes)
        self.assertIn("DUPLICATE_CONTENT", codes)
        self.assertIn("MISSING_FIELD", codes)
        self.assertIn("LABEL_CONFLICT", codes)
        for item in report["review_queue"]["items"]:
            self.assertTrue(item["row_ids"], item["issue_code"])
            self.assertTrue(item["review_id"])
        self.assertTrue(report["review_queue"]["export_path"] is not None if "export_path" in report["review_queue"] else True)

    def test_review_decision_and_export(self):
        report = data_diagnostics.diagnose_dataset(self.data, dataset_id="d1",
                                                   review_root=p14_workspace.review_root())
        item = report["review_queue"]["items"][0]
        review_store.decide(item["review_id"], "confirmed", "人工确认")
        items = review_store.list_reviews(dataset_id="d1")
        self.assertEqual(next(x for x in items if x["review_id"] == item["review_id"])["status"], "confirmed")
        out = os.path.join(self.tmp.name, "review.jsonl")
        exp = review_store.export("d1", out)
        self.assertTrue(os.path.isfile(exp["path"]))
        all_items = review_store.list_reviews()
        self.assertTrue(any(x["review_id"] == item["review_id"] for x in all_items))

    def test_version_compare_is_read_only(self):
        report = data_diagnostics.diagnose_dataset(self.data, dataset_id="d2",
                                                   version_root=p14_workspace.versions_root())
        self.assertTrue(report["data_version"]["manifest"]["file_sha256"])
        diff = data_versions.compare_versions(self.old, self.data)
        self.assertEqual(diff["schema"], "yuejian.data_version_diff.v1")
        self.assertEqual(diff["added"]["count"], 2)
        self.assertTrue(diff["schema_changed"] is False)
        self.assertEqual(open(self.old, encoding="utf-8").read(), "".join(
            json.dumps(r, ensure_ascii=False) + "\n" for r in self.rows[:3]))


if __name__ == "__main__":
    unittest.main()
