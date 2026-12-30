# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

from agent.task_wizard import build_wizard


class P10WizardTest(unittest.TestCase):
    def _write(self, rows):
        fd, path = tempfile.mkstemp(suffix=".jsonl")
        os.close(fd)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.addCleanup(lambda: os.path.exists(path) and os.remove(path))
        return path

    def test_text_classification_mapping(self):
        path = self._write([{"id": "1", "text": "hello", "gold": "normal"}])
        out = build_wizard(path, task="text_classification", cfg={"datasets": {}})
        self.assertEqual(out["status"], "ready")
        self.assertEqual(out["field_mapping"]["text"], "text")
        self.assertEqual(out["field_mapping"]["label"], "gold")
        self.assertIn("accuracy", out["metrics"])

    def test_image_anomaly_missing_mask_is_reported(self):
        path = self._write([{"id": "1", "image_path": "a.png", "label": 0, "score": 0.1}])
        out = build_wizard(path, task="image_anomaly", cfg={"datasets": {}})
        self.assertIn("mask", out["missing_fields"])
        self.assertIn("image_auroc", out["metrics"])

    def test_unsupported_task_rejected(self):
        path = self._write([{"id": "1"}])
        with self.assertRaises(Exception):
            build_wizard(path, task="not_a_task", cfg={"datasets": {}})


if __name__ == "__main__":
    unittest.main()
