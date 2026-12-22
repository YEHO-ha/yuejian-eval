import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import annotate_kit as ak  # noqa: E402


def dump(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


class GoldFromBlindTest(unittest.TestCase):
    def test_gold_from_expected(self):
        rows = [{"id": "a", "claim": "c", "evidence": "e", "expected": "supports"},
                {"id": "b", "claim": "c", "evidence": "e", "expected": "refutes"}]
        got = ak.sample(rows, n=2, gold_field="expected")
        self.assertEqual({r["gold"] for r in got}, {"supports", "refutes"})

    def test_blind_strips_answer_and_hint(self):
        rows = [{"id": "a", "claim": "c", "evidence": "e", "expected": "supports"}]
        out = ak.blind_strip(rows)
        self.assertEqual(out[0], {"id": "a", "claim": "c", "evidence": "e"})

    def test_cli_blind_writes_key_file(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "d.jsonl"); out = os.path.join(d, "pilot.jsonl"); key = os.path.join(d, "key.jsonl")
        dump(p, [{"id": "a", "claim": "c", "evidence": "e", "expected": "supports"}])
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ak.main(["sample", "--data", p, "--n", "1", "--out", out,
                          "--gold-from", "expected", "--blind", "--key-out", key])
        self.assertEqual(rc, 0)
        sheet = [json.loads(l) for l in open(out, encoding="utf-8") if l.strip()]
        self.assertNotIn("gold", sheet[0])
        self.assertNotIn("expected", sheet[0])
        self.assertIsNone(sheet[0]["label"])
        keys = [json.loads(l) for l in open(key, encoding="utf-8") if l.strip()]
        self.assertEqual(keys[0]["gold"], "supports")

    def test_kappa_on_filled_sheets(self):
        d = tempfile.mkdtemp()
        a = os.path.join(d, "a.jsonl"); b = os.path.join(d, "b.jsonl")
        dump(a, [{"id": "1", "label": "supports"}, {"id": "2", "label": "refutes"}, {"id": "3", "label": "insufficient"}])
        dump(b, [{"id": "1", "label": "supports"}, {"id": "2", "label": "supports"}, {"id": "3", "label": "insufficient"}])
        rep = ak.kappa(ak._load(a), ak._load(b))
        self.assertEqual(rep["n_common"], 3)
        self.assertAlmostEqual(rep["observed_agreement"], 0.6667, places=3)
    def test_compare_sheet_vs_key(self):
        sheet = [{"id": "1", "label": "supports"}, {"id": "2", "label": "insufficient"},
                 {"id": "3", "label": None}, {"id": "9", "label": "refutes"}]
        key = [{"id": "1", "gold": "supports"}, {"id": "2", "gold": "refutes"}, {"id": "3", "gold": "supports"}]
        rep = ak.compare(sheet, key)
        self.assertEqual(rep["n"], 2)
        self.assertEqual(rep["observed_agreement"], 0.5)
        self.assertEqual(rep["confusion_key_to_sheet"]["refutes"]["insufficient"], 1)
        self.assertEqual([d["id"] for d in rep["disagreements"]], ["2"])
        self.assertIn("3", rep["missing_or_unlabeled"])
        self.assertIn("9", rep["missing_or_unlabeled"])

    def test_compare_cli_writes_json(self):
        d = tempfile.mkdtemp()
        s = os.path.join(d, "s.jsonl"); k = os.path.join(d, "k.jsonl"); o = os.path.join(d, "o.json")
        dump(s, [{"id": "1", "label": "supports"}])
        dump(k, [{"id": "1", "gold": "supports"}])
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ak.main(["compare", "--sheet", s, "--key", k, "--out", o])
        self.assertEqual(rc, 0)
        self.assertEqual(json.load(open(o, encoding="utf-8"))["observed_agreement"], 1.0)
    def test_compare_many_batch(self):
        d = tempfile.mkdtemp()
        key = [{"id": "1", "gold": "supports"}, {"id": "2", "gold": "refutes"}]
        sheets = {"A": [{"id": "1", "label": "supports"}, {"id": "2", "label": "refutes"}],
                  "B": [{"id": "1", "label": "supports"}, {"id": "2", "label": "supports"}]}
        rep = ak.compare_many(sheets, key)
        self.assertEqual(rep["per_sheet"]["A"]["observed_agreement"], 1.0)
        self.assertEqual(rep["per_sheet"]["B"]["observed_agreement"], 0.5)
        self.assertIn("A|B", rep["pairwise_kappa"])

    def test_compare_sheet_dir_cli(self):
        d = tempfile.mkdtemp(); sd = os.path.join(d, "sheets"); os.makedirs(sd)
        k = os.path.join(d, "key.jsonl"); o = os.path.join(d, "rep.json")
        dump(k, [{"id": "1", "gold": "supports"}])
        dump(os.path.join(sd, "A.jsonl"), [{"id": "1", "label": "supports"}])
        dump(os.path.join(sd, "B.jsonl"), [{"id": "1", "label": "refutes"}])
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ak.main(["compare", "--sheet-dir", sd, "--key", k, "--out", o])
        self.assertEqual(rc, 0)
        rep = json.load(open(o, encoding="utf-8"))
        self.assertEqual(sorted(rep["per_sheet"]), ["A", "B"])
        self.assertEqual(rep["per_sheet"]["B"]["observed_agreement"], 0.0)
    def test_status_needs_annotation_then_ready(self):
        empty = {"A": [{"id": "1", "label": None}], "B": [{"id": "1", "label": None}]}
        rep = ak.status(empty)
        self.assertEqual(rep["verdict"], "NEEDS_ANNOTATION")
        self.assertTrue(rep["blockers"])
        done = {"A": [{"id": "1", "label": "supports"}, {"id": "2", "label": "refutes"}],
                "B": [{"id": "1", "label": "supports"}, {"id": "2", "label": "supports"}]}
        rep2 = ak.status(done, [{"id": "1", "gold": "supports"}, {"id": "2", "gold": "refutes"}])
        self.assertEqual(rep2["verdict"], "KAPPA_READY")
        self.assertFalse(rep2["blockers"])
        self.assertIn("A|B", rep2["pairwise_kappa"])
        self.assertEqual(rep2["agreement_with_key"]["A"], 1.0)

    def test_status_cli(self):
        d = tempfile.mkdtemp(); sd = os.path.join(d, "s"); os.makedirs(sd)
        k = os.path.join(d, "k.jsonl"); o = os.path.join(d, "st.json")
        dump(k, [{"id": "1", "gold": "supports"}])
        dump(os.path.join(sd, "A.jsonl"), [{"id": "1", "label": None}])
        with contextlib.redirect_stdout(io.StringIO()):
            rc = ak.main(["status", "--sheet-dir", sd, "--key", k, "--out", o])
        self.assertEqual(rc, 0)
        rep = json.load(open(o, encoding="utf-8"))
        self.assertEqual(rep["verdict"], "NEEDS_ANNOTATION")
        self.assertEqual(rep["sheets"]["A"]["filled_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
