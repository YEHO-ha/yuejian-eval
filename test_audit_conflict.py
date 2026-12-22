import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import audit_data as ad  # noqa: E402


class ConflictReportTest(unittest.TestCase):
    def test_negation_mismatch_flagged(self):
        rows = [{"id": "a", "claim": "他不是醫生", "evidence": "他是醫生", "label": "supports"},
                {"id": "b", "claim": "他是醫生", "evidence": "他是醫生", "label": "supports"}]
        rep = ad.conflict_report(rows)
        ids = [x["id"] for x in rep["items"]]
        self.assertIn("a", ids)
        self.assertNotIn("b", ids)
        self.assertGreaterEqual(rep["by_reason"]["negation_polarity_opposite"], 1)

    def test_number_missing_flagged(self):
        rows = [{"id": "x", "claim": "他在1965年出生", "evidence": "他在1955年出生", "label": "refutes"}]
        rep = ad.conflict_report(rows)
        self.assertEqual(rep["items"][0]["num_missing"], 1)
        self.assertIn("number_missing_from_evidence", rep["items"][0]["reasons"])

    def test_low_overlap_flagged(self):
        rows = [{"id": "y", "claim": "苹果是水果", "evidence": "地球绕太阳公转", "label": "insufficient"}]
        rep = ad.conflict_report(rows)
        self.assertIn("low_lexical_overlap", rep["items"][0]["reasons"])

    def test_clean_pair_not_flagged(self):
        rows = [{"id": "z", "claim": "他在1955年出生", "evidence": "他在1955年出生", "label": "supports"}]
        self.assertEqual(ad.conflict_report(rows)["flagged"], 0)

    def test_cli_writes_file_and_does_not_modify_input(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "s.jsonl")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": "a", "claim": "他不是醫生", "evidence": "他是醫生", "label": "supports"}, ensure_ascii=False) + "\n")
        before = open(p, encoding="utf-8").read()
        out = os.path.join(d, "conflicts.json")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ad.main(["--data", p, "--conflict-report", "--conflict-out", out])
        self.assertEqual(rc, 0)
        self.assertEqual(before, open(p, encoding="utf-8").read())  # audit must not touch the data
        rep = json.load(open(out, encoding="utf-8"))
        self.assertEqual(rep["flagged"], 1)


if __name__ == "__main__":
    unittest.main()
