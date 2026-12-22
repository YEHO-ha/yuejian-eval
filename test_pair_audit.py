import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import pair_audit as pa  # noqa: E402


def row(label="supports", neg_label="insufficient", ev="证据A", neg="证据B", claim="声明"):
    return {"claim": claim, "evidence": ev, "label": label, "neg_evidence": neg, "neg_label": neg_label}


class PairAuditTest(unittest.TestCase):
    def test_clean_pairs_pass(self):
        rep = pa.audit([row(), row("refutes", "insufficient")])
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["rows"], 2)
        self.assertEqual(rep["label_counts"], {"supports": 1, "refutes": 1})

    def test_identical_negative_detected(self):
        rep = pa.audit([row(ev="同一句", neg="同一句")])
        self.assertFalse(rep["ok"])
        self.assertEqual(rep["problems"][0]["error"], "neg_equals_pos")

    def test_same_label_negative_detected(self):
        rep = pa.audit([row("supports", "supports")])
        self.assertFalse(rep["ok"])
        self.assertIn("neg_label_equals_label", [p["error"] for p in rep["problems"]])
        # explicit override allows it
        self.assertTrue(pa.audit([row("supports", "supports")], allow_same_label=True)["ok"])

    def test_missing_field_and_bad_label(self):
        rep = pa.audit([{"claim": "c", "evidence": "", "label": "supports", "neg_evidence": "n"}])
        errors = [p["error"] for p in rep["problems"]]
        self.assertIn("missing_field", errors)
        rep2 = pa.audit([row(label="maybe")])
        self.assertIn("bad_label", [p["error"] for p in rep2["problems"]])

    def test_cli_exit_codes(self):
        d = tempfile.mkdtemp()
        good = os.path.join(d, "good.jsonl"); bad = os.path.join(d, "bad.jsonl")
        with open(good, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(row(), ensure_ascii=False) + "\n")
        with open(bad, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(row(ev="x", neg="x"), ensure_ascii=False) + "\n")
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(pa.main(["--data", good]), 0)
            self.assertEqual(pa.main(["--data", bad]), 1)


if __name__ == "__main__":
    unittest.main()
