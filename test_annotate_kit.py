import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import annotate_kit as ak  # noqa: E402


def r(i, gold="supports", label=None):
    return {"id": i, "claim": "c", "evidence": "e", "gold": gold, "label": label}


class AnnotateKitTest(unittest.TestCase):
    def test_sample_stratified_deterministic(self):
        rows = [r(f"s{i}", "supports") for i in range(10)] + [r(f"x{i}", "refutes") for i in range(10)]
        a = ak.sample(rows, n=6, seed=1)
        b = ak.sample(rows, n=6, seed=1)
        self.assertEqual([x["id"] for x in a], [x["id"] for x in b])
        self.assertEqual(len(a), 6)
        self.assertEqual(len({x["id"] for x in a}), 6)

    def test_sample_prefers_uncertain(self):
        rows = [r(f"i{i}") for i in range(5)]
        probs = [{"id": f"i{i}", "probs": ([0.9, 0.1, 0.0] if i else [0.34, 0.33, 0.33])} for i in range(5)]
        out = ak.sample(rows, n=3, seed=1, probs=probs, uncertain_frac=0.34)
        self.assertIn("i0", [x["id"] for x in out])

    def test_suggest_attaches_hint_only(self):
        rows = [r("s0"), r("s1")]
        probs = [{"id": "s0", "probs": [0.7, 0.2, 0.1]}, {"id": "s1", "probs": [0.1, 0.8, 0.1]}]
        out = ak.sample(rows, n=2, seed=1, probs=probs, suggest=True)
        by = {x["id"]: x for x in out}
        self.assertEqual(by["s0"]["suggested_label"], "supports")
        self.assertEqual(by["s1"]["suggested_label"], "refutes")
        self.assertAlmostEqual(by["s0"]["suggested_conf"], 0.7)
        self.assertAlmostEqual(by["s0"]["suggested_margin"], 0.5)
        self.assertNotIn("label", [k for k in by["s0"] if by["s0"][k] in ak.LABELS])

    def test_auto_archive_split(self):
        rows = [
            {"id": "a", "order": ak.LABELS, "probs": [0.95, 0.03, 0.02], "gold": "supports"},
            {"id": "b", "order": ak.LABELS, "probs": [0.4, 0.35, 0.25], "gold": "refutes"},
            {"id": "c", "order": ak.LABELS, "probs": [0.92, 0.05, 0.03], "gold": "refutes"},
        ]
        rep = ak.auto_archive(rows, 0.9, 0.5)
        self.assertEqual(rep["stats"]["auto_n"], 2)          # a and c are confident
        self.assertEqual(rep["auto"], ["a", "c"])
        self.assertEqual(rep["stats"]["auto_acc"], 0.5)      # c is confidently wrong
        self.assertEqual(rep["stats"]["human_n"], 1)

    def test_check_incomplete(self):
        rep = ak.check([r("a", label="supports"), r("b", label=None), r("c", label="bogus")])
        self.assertEqual(rep["missing_or_invalid"], 2)
        self.assertFalse(rep["complete"])

    def test_check_complete(self):
        rep = ak.check([r("a", label="supports"), r("b", label="insufficient", )])
        rep2 = ak.check([{"id": "a", "label": "refutes", "confidence": 2}])
        self.assertTrue(rep["complete"])
        self.assertTrue(rep2["complete"])

    def test_kappa_perfect(self):
        a = [{"id": str(i), "label": "supports"} for i in range(4)]
        b = [{"id": str(i), "label": "supports"} for i in range(4)]
        rep = ak.kappa(a, b)
        self.assertAlmostEqual(rep["cohen_kappa"], 1.0)
        self.assertEqual(rep["interpretation"], "good")

    def test_kappa_known_value(self):
        # classic 2x2-ish: 10 items, agreement 8/10, chance 0.5 -> kappa 0.6
        a = [{"id": str(i), "label": ("supports" if i < 5 else "refutes")} for i in range(10)]
        b = [{"id": str(i), "label": ("supports" if i < 4 else "refutes")} for i in range(10)]
        # agreements: i0-3 supports (4), i5-9 refutes (5) = 9/10; a counts 5/5, b 4/6
        rep = ak.kappa(a, b)
        self.assertAlmostEqual(rep["observed_agreement"], 0.9)
        exp = (5 / 10) * (4 / 10) + (5 / 10) * (6 / 10)
        self.assertAlmostEqual(rep["cohen_kappa"], round((0.9 - exp) / (1 - exp), 4))

    def test_cli_sample_and_check(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.jsonl")
            with open(p, "w", encoding="utf-8") as fh:
                for i in range(5):
                    fh.write(json.dumps(r(f"i{i}"), ensure_ascii=False) + "\n")
            out = os.path.join(d, "pilot.jsonl")
            self.assertEqual(ak.main(["sample", "--data", p, "--n", "3", "--out", out]), 0)
            self.assertEqual(len(ak._load(out)), 3)
            self.assertTrue(all(x["label"] is None for x in ak._load(out)))


if __name__ == "__main__":
    unittest.main()
