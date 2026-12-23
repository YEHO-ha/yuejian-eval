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


class ShortcutAuditTest(unittest.TestCase):
    @staticmethod
    def cue(i, flag, label):
        return {"id": i, "claim": "c", "evidence": "e" * 20, "label": label, "num_mismatch": flag}

    def test_perfect_shortcut_warns(self):
        rows = [self.cue("a", 1, "refutes"), self.cue("b", 1, "refutes"),
                self.cue("c", 0, "supports"), self.cue("d", 0, "supports")]
        rep = ad.shortcut_audit(rows, "num_mismatch")
        self.assertEqual(rep["positive_label"], "refutes")
        self.assertAlmostEqual(rep["precision"], 1.0)
        self.assertAlmostEqual(rep["recall"], 1.0)
        self.assertTrue(rep["shortcut_risk"])
        self.assertIn("SHORTCUT RISK", rep["verdict"])

    def test_weak_cue_not_flagged(self):
        rows = [self.cue("a", 1, "refutes"), self.cue("b", 0, "refutes"),
                self.cue("c", 1, "supports"), self.cue("d", 0, "supports"),
                self.cue("e", 0, "refutes"), self.cue("f", 1, "supports")]
        rep = ad.shortcut_audit(rows, "num_mismatch", positive="refutes")
        self.assertFalse(rep["shortcut_risk"])
        self.assertLess(rep["recall"], 0.95)

    def test_missing_cue_counted(self):
        rows = [self.cue("a", 1, "refutes"), {"id": "b", "claim": "c", "evidence": "e" * 20, "label": "refutes"}]
        rep = ad.shortcut_audit(rows, "num_mismatch")
        self.assertEqual(rep["cue_missing"], 1)

    def test_cli_shortcut(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "d.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                for i, (flag, lab) in enumerate([(1, "refutes"), (1, "refutes"), (0, "supports"), (0, "supports")]):
                    fh.write(json.dumps(self.cue(str(i), flag, lab), ensure_ascii=False) + "\n")
            out = os.path.join(d, "s.json")
            rc = ad.main(["--data", p, "--shortcut-cue", "num_mismatch", "--shortcut-out", out])
            self.assertEqual(rc, 0)
            rep = json.load(open(out, encoding="utf-8"))
            self.assertTrue(rep["shortcut_risk"])

    def test_multi_cue_ranks_risk(self):
        rows = [self.cue("a", 1, "refutes"), self.cue("b", 1, "refutes"),
                self.cue("c", 0, "supports"), self.cue("d", 0, "supports")]
        for i, r in enumerate(rows):
            r["weak_cue"] = [1, 0, 1, 0][i]
        rep = ad.shortcut_audit_multi(rows, ["weak_cue", "num_mismatch"])
        self.assertEqual(rep["positive_label"], "refutes")
        self.assertEqual(rep["risk_fields"], ["num_mismatch"])
        self.assertEqual(rep["cues"][0]["cue_field"], "num_mismatch")
        self.assertIn("SHORTCUT RISK", rep["verdict"])

    def test_multi_cue_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "d.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                for i, (flag, lab) in enumerate([(1, "refutes"), (1, "refutes"), (0, "supports"), (0, "supports")]):
                    r = self.cue(str(i), flag, lab)
                    r["other"] = 0
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            out = os.path.join(d, "m.json")
            rc = ad.main(["--data", p, "--shortcut-cues", "other,num_mismatch", "--shortcut-out", out])
            self.assertEqual(rc, 0)
            rep = json.load(open(out, encoding="utf-8"))
            self.assertEqual(rep["risk_fields"], ["num_mismatch"])

    def test_derive_cues_numeric_conflict(self):
        rows = [
            {"id": "1", "claim": "公司于2019年成立。", "evidence": "该公司于2020年正式成立。", "label": "refutes"},
            {"id": "2", "claim": "公司于2019年成立。", "evidence": "该公司于2019年正式成立。", "label": "supports"},
        ]
        out = ad.derive_cues(rows)
        self.assertEqual(out[0]["num_mismatch"], 1)
        self.assertEqual(out[1]["num_mismatch"], 0)
        rep = ad.shortcut_audit_multi(out, list(ad.AUTO_CUES), positive="refutes")
        self.assertIn("num_mismatch", rep["risk_fields"])

    def test_derive_cues_missing_evidence_is_none(self):
        out = ad.derive_cues([{"id": "x", "claim": "c", "label": "refutes"}])
        self.assertIsNone(out[0]["num_mismatch"])

    def test_auto_cli(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "d.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(json.dumps({"id": "1", "claim": "公司于2019年成立。",
                                     "evidence": "该公司于2020年正式成立。", "label": "refutes"}, ensure_ascii=False) + "\n")
                fh.write(json.dumps({"id": "2", "claim": "公司于2019年成立。",
                                     "evidence": "该公司于2019年正式成立。", "label": "supports"}, ensure_ascii=False) + "\n")
            out = os.path.join(d, "a.json")
            rc = ad.main(["--data", p, "--shortcut-auto", "--shortcut-out", out])
            self.assertEqual(rc, 0)
            rep = json.load(open(out, encoding="utf-8"))
            self.assertEqual(rep["auto_cues"], list(ad.AUTO_CUES))
            self.assertIn("num_mismatch", rep["risk_fields"])





if __name__ == "__main__":
    unittest.main()
