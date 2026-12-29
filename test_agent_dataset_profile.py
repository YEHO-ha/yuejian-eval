import json
import os
import tempfile
import unittest

from agent.compatibility import CompatibilityError, check_task_compatibility
from agent.dataset_profile import profile_dataset


def _write(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


class DatasetProfileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="yj_profile_")
        self.relation = os.path.join(self.tmp, "smoke.jsonl")
        _write(self.relation, [{"id": "1", "claim": "a", "evidence": "b", "gold": "supports"}])
        self.ragtruth = os.path.join(self.tmp, "ragtruth50.jsonl")
        _write(self.ragtruth, [{"id": "2", "text": "answer", "context": "ctx",
                                "gold": 1, "gold_spans": [0, 2]}])
        self.cfg = {"data_roots": [self.tmp], "datasets": {}}

    def test_relation_dataset_profile(self):
        p = profile_dataset(self.relation, cfg=self.cfg)
        self.assertEqual(p["schema"], "yuejian.dataset_profile.v1")
        self.assertTrue(p["task_support"]["relation_eval"]["ok"])
        self.assertEqual(p["mapping"], {"id": "id", "claim": "claim", "evidence": "evidence", "gold": "gold"})

    def test_ragtruth_is_not_silently_promoted_to_relation(self):
        p = profile_dataset(self.ragtruth, cfg=self.cfg)
        self.assertFalse(p["task_support"]["relation_eval"]["ok"])
        self.assertIn("RAGTruth", p["task_support"]["relation_eval"]["reason"])
        self.assertTrue(p["task_support"]["data_quality"]["ok"])
        self.assertIn("data_quality", p["suggested_tasks"])
        with self.assertRaises(CompatibilityError) as ctx:
            check_task_compatibility({"task": "relation_eval", "dataset": self.ragtruth}, cfg=self.cfg)
        self.assertEqual(ctx.exception.details["code"], "dataset_task_incompatible")
        self.assertIn("data_quality", ctx.exception.details["suggested_tasks"])

    def test_unknown_fields_are_low_confidence_not_guessed(self):
        path = os.path.join(self.tmp, "unknown.jsonl")
        _write(path, [{"whatever": "x", "another": "y"}])
        p = profile_dataset(path, cfg=self.cfg)
        self.assertEqual(p["mapping_confidence"], "low")
        self.assertFalse(p["task_support"]["relation_eval"]["ok"])


if __name__ == "__main__":
    unittest.main()
