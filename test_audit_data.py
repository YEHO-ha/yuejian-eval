import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import audit_data as ad  # noqa: E402


def row(i, claim="c", evidence="e" * 20, label="supports"):
    return {"id": i, "claim": claim, "evidence": evidence, "label": label}


class AuditDataTest(unittest.TestCase):
    def test_clean(self):
        rep = ad.audit([row("a"), row("b")])
        self.assertEqual(rep["n"], 2)
        self.assertEqual(rep["duplicate_id_count"], 0)
        self.assertFalse(rep["imbalanced"])
        self.assertEqual(rep["verdict"], "OK")

    def test_duplicates_and_missing(self):
        rep = ad.audit([row("a"), row("a"), {"id": "b", "claim": "", "evidence": ""}])
        self.assertEqual(rep["duplicate_id_count"], 1)
        self.assertGreater(rep["missing"]["claim"], 0)
        self.assertIn("duplicate_ids", rep["verdict"])

    def test_imbalanced(self):
        rows = [row(str(i), label="supports") for i in range(9)] + [row("x", label="refutes")]
        rep = ad.audit(rows)
        self.assertTrue(rep["imbalanced"])

    def test_reference_relation_label(self):
        rows = [{"id": "1", "claim": "c", "evidence": "e" * 20, "reference": {"relation": "refutes"}}]
        rep = ad.audit(rows)
        self.assertEqual(rep["label_counts"].get("refutes"), 1)

    def test_near_duplicate(self):
        rows = [row("a", evidence="同样的证据句子内容"), row("b", evidence="同样的证据句子内容")]
        rep = ad.audit(rows)
        self.assertGreaterEqual(rep["near_duplicate_groups"], 1)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "d.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(row("a"), ensure_ascii=False) + "\n")
            out = os.path.join(d, "o.json")
            rc = ad.main(["--data", p, "--out", out])
            self.assertEqual(rc, 0)
            self.assertEqual(json.load(open(out, encoding="utf-8"))["n"], 1)


if __name__ == "__main__":
    unittest.main()
