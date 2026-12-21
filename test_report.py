"""A5/A7 report tests. Run: python -m unittest test_report."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yuejian_eval as y


class Report(unittest.TestCase):
    def setUp(self):
        self.s = y.load("data/examples.jsonl")
        self.p = y.load("data/demo-b.jsonl", self.s)
        self.r = y.evaluate(self.s, self.p)

    def test_per_class_and_worst_case(self):
        for label in y.LABELS:
            self.assertIn(label, self.r["per_class"])
        self.assertIn("worst_case_normal_fpr", self.r)
        self.assertGreaterEqual(self.r["worst_case_normal_fpr"], self.r["normal_fpr"])

    def test_export_json_share(self):
        full = json.loads(y.export_report(self.r, "json", False))
        self.assertIn("items", full)
        shared = json.loads(y.export_report(self.r, "json", True))
        self.assertNotIn("items", shared)

    def test_export_csv_and_md(self):
        self.assertIn("id,status", y.export_report(self.r, "csv"))
        self.assertTrue(y.export_report(self.r, "md").startswith("# YueJian Eval report"))

    def test_cli_report_writes_file(self):
        d = tempfile.mkdtemp()
        out = os.path.join(d, "rep.md")
        rc = subprocess.run([sys.executable, "yuejian_eval.py", "data/examples.jsonl",
                             "--predictions", "data/demo-b.jsonl",
                             "--report", out, "--report-format", "md"],
                            cwd=Path(__file__).resolve().parent, capture_output=True, text=True)
        self.assertEqual(rc.returncode, 0, rc.stderr)
        self.assertTrue(Path(out).read_text(encoding="utf-8").startswith("# YueJian Eval report"))


if __name__ == "__main__":
    unittest.main()
