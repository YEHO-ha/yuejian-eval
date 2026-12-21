import unittest
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import yuejian_eval as y


class Evaluation(unittest.TestCase):
    def setUp(self):
        self.s = y.load("data/examples.jsonl")
        self.p = y.load("data/demo-b.jsonl", self.s)

    def test_metrics(self):
        r = y.evaluate(self.s, self.p)
        self.assertEqual(r["scored"], 34)
        self.assertEqual(r["normal_fpr"], 0)
        self.assertEqual(r["char_f1"], 1)
        self.assertLess(r["macro_f1"], 1)

    def test_equal_scores(self):
        a = y.evaluate(self.s, y.load("data/demo-a.jsonl", self.s))
        b = y.evaluate(self.s, self.p)
        y.compare(a, b)
        self.assertEqual(a["macro_f1"], b["macro_f1"])
        self.assertEqual(sum(bool(i["changes"]) for i in b["items"].values()), 2)

    def test_missing(self):
        self.assertEqual(y.evaluate(self.s, {})["status"], {"missing": 36})

    def test_no_labels(self):
        for s in self.s.values():
            del s["reference"]
        self.assertIsNone(y.evaluate(self.s, self.p)["macro_f1"])

    def test_unicode(self):
        r = self.s["g04-yue-2"]
        r["reference"]["spans"][0]["start"] += 1
        with self.assertRaises(ValueError):
            y.validate_label(r["reference"], r)

    def test_invalid_citation(self):
        r = self.s["g01-en-1"]
        r["reference"]["evidence_ids"] = ["E9"]
        with self.assertRaises(ValueError):
            y.validate_label(r["reference"], r)

    def test_duplicate(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "rows"
            p.write_text((json.dumps(next(iter(self.s.values()))) + "\n") * 2)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                y.load(p)

    def test_html(self):
        self.s["g01-en-1"]["question"] = "<script>private</script>"
        r = y.evaluate(self.s, self.p)
        self.assertNotIn("private", y.render(r, self.s, self.p, False))
        self.assertIn("&lt;script&gt;", y.render(r, self.s, self.p, True))

    def test_stress(self):
        edits = json.loads(Path("data/edits.json").read_text(encoding="utf-8"))
        probes = y.stress(self.s, edits)
        self.assertEqual(len(probes), 5)
        for r in probes.values():
            parent = self.s[r["parent_id"]]
            self.assertNotIn("reference", r)
            self.assertEqual(r["answer"], parent["answer"])
            self.assertNotEqual(r["evidence"], parent["evidence"])

    def test_outcomes(self):
        a = y.summary(self.s, y.load("data/demo-a.jsonl", self.s))
        b = y.summary(self.s, self.p)
        y.compare(a,b)
        self.assertEqual(b["regression"], {"修复":1,"退化":1,"保持正确":32,"未完成":2})
        self.assertEqual(b["by_language"]["zh"]["total"],12)

    def test_group_leak(self):
        self.s["g01-en-1"]["split"] = "train"
        self.s["g01-zh-1"]["split"] = "test"
        self.assertEqual(y.audit(self.s)["cross_split_groups"], ["g01"])

    def test_adapter(self):
        class Stub:
            def predict(self, row):
                if "reference" in row or "id" in row:
                    raise RuntimeError()
                return {"status":"abstained","reason":"example"}
        self.assertTrue(all(p["status"]=="abstained" for p in y.infer(self.s,Stub())))
