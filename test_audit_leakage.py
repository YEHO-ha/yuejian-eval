# -*- coding: utf-8 -*-
"""Tests for cross-split leakage audit added to audit_data."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

from tools.audit_data import leakage_audit, main  # noqa: E402
import json  # noqa: E402


def _rows(*specs):
    # spec: (id, group, claim, evidence)
    return [{"id": i, "group_id": g, "claim": c, "evidence": e} for (i, g, c, e) in specs]


class LeakageAuditTest(unittest.TestCase):
    def test_clean_no_leak(self):
        splits = {
            "train": _rows(("t1", "G1", "claim A", "ev A"), ("t2", "G2", "claim B", "ev B")),
            "test": _rows(("e1", "G3", "claim C", "ev C")),
        }
        rep = leakage_audit(splits)
        self.assertEqual(rep["group_across_splits"], 0)
        self.assertEqual(rep["id_across_splits"], 0)
        self.assertEqual(rep["content_across_splits"], 0)
        self.assertIn("OK", rep["verdict"])

    def test_group_leak_across_splits(self):
        splits = {
            "train": _rows(("t1", "SHARED", "claim A", "ev A")),
            "test": _rows(("e1", "SHARED", "claim Z", "ev Z")),
        }
        rep = leakage_audit(splits)
        self.assertEqual(rep["group_across_splits"], 1)
        self.assertEqual(rep["group_examples"]["SHARED"], ["test", "train"])
        self.assertIn("groups across splits", rep["verdict"])

    def test_id_leak_across_splits(self):
        splits = {
            "train": _rows(("dup", "G1", "claim A", "ev A")),
            "test": _rows(("dup", "G2", "claim B", "ev B")),
        }
        rep = leakage_audit(splits)
        self.assertEqual(rep["id_across_splits"], 1)
        self.assertIn("ids across splits", rep["verdict"])

    def test_content_dup_diff_id(self):
        splits = {
            "train": _rows(("t1", "G1", "same claim", "same evidence")),
            "test": _rows(("e1", "G2", "same claim", "same evidence")),
        }
        rep = leakage_audit(splits)
        # different id/group but identical normalized claim+evidence -> content leak
        self.assertEqual(rep["content_across_splits"], 1)
        self.assertIn("identical claim+evidence", rep["verdict"])

    def test_whitespace_normalized_content(self):
        splits = {
            "train": _rows(("t1", "G1", "a  b", "e   v")),
            "test": _rows(("e1", "G2", "ab", "ev")),
        }
        rep = leakage_audit(splits)
        self.assertEqual(rep["content_across_splits"], 1)

    def test_cli_split_field_single_file(self):
        rows = [
            {"id": "1", "group_id": "G", "claim": "c", "evidence": "e", "split": "train"},
            {"id": "2", "group_id": "G", "claim": "c2", "evidence": "e2", "split": "test"},
        ]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            path = fh.name
        try:
            import io
            from contextlib import redirect_stdout
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = main(["--leakage", f"all={path}", "--split-field", "split"])
            self.assertEqual(rc, 0)
            rep = json.loads(buf.getvalue())
            self.assertEqual(rep["group_across_splits"], 1)
            self.assertEqual(set(rep["splits"].keys()), {"train", "test"})
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main()
