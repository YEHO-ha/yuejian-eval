"""repro_audit: documented metrics reproduce from raw preds -> pass/fail."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import repro_audit as ra  # noqa: E402

LABELS = ("supports", "refutes", "insufficient")


def rows(n, conf, gold, pred):
    out = []
    for i in range(n):
        rest = (1.0 - conf) / 2
        probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
                 "insufficient": [rest, rest, conf]}[pred]
        out.append({"id": str(i), "gold": gold, "order": list(LABELS), "probs": probs})
    return out


class ReproAuditTest(unittest.TestCase):
    def _write(self, td, name, rs):
        p = os.path.join(td, name)
        with open(p, "w", encoding="utf-8") as fh:
            for r in rs:
                fh.write(json.dumps(r) + "\n")
        return p

    def test_self_consistent_spec_matches(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "p.jsonl", rows(40, 0.9, "supports", "supports"))
            computed = ra.compute(ra._load(p))
            spec = {"items": [{"name": "m", "preds": "p.jsonl",
                               "expect": {k: computed[k] for k in ("acc", "ece10", "aurc", "median_T")}}]}
            rep = ra.run(spec, base_dir=td)
            self.assertTrue(rep["all_match"], rep["diffs"])

    def test_mismatch_detected(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "p.jsonl", rows(40, 0.9, "supports", "supports"))
            spec = {"items": [{"name": "m", "preds": "p.jsonl", "expect": {"acc": 0.5}}]}
            rep = ra.run(spec, base_dir=td)
            self.assertFalse(rep["all_match"])
            self.assertGreaterEqual(rep["n_diffs"], 1)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            p = self._write(td, "p.jsonl", rows(30, 0.9, "supports", "supports"))
            computed = ra.compute(ra._load(p))
            good = os.path.join(td, "good.json")
            json.dump({"items": [{"name": "m", "preds": "p.jsonl", "expect": {"acc": computed["acc"]}}]},
                      open(good, "w"))
            bad = os.path.join(td, "bad.json")
            json.dump({"items": [{"name": "m", "preds": "p.jsonl", "expect": {"acc": 0.123}}]}, open(bad, "w"))
            self.assertEqual(ra.main(["--spec", good]), 0)
            self.assertEqual(ra.main(["--spec", bad]), 1)
            self.assertEqual(ra.main(["--spec", bad, "--allow-mismatch"]), 0)

    def test_real_fixture_values(self):
        f = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")
        if not os.path.exists(f):
            self.skipTest("fixture missing")
        spec = {"rule": {"min_acc": 0.85, "min_coverage": 0.2},
                "items": [{"name": "g18", "preds": f,
                           "expect": {"acc": 0.6806, "ece10": 0.0634, "aurc": 0.2132, "ship": True}}]}
        rep = ra.run(spec, base_dir=HERE)
        self.assertTrue(rep["all_match"], rep["diffs"])


    def test_packaged_spec_all_match(self):
        spec_path = os.path.join(HERE, "tools", "data", "repro_spec_demo.json")
        if not os.path.exists(spec_path):
            self.skipTest("packaged spec missing")
        spec = json.load(open(spec_path, encoding="utf-8"))
        rep = ra.run(spec, base_dir=os.path.join(HERE, "tools", "data"))
        self.assertTrue(rep["all_match"], rep["diffs"])

    def test_all_example_specs_all_match(self):
        """Every spec under examples/repro_specs must reproduce (regression manifest)."""
        d = os.path.join(HERE, "examples", "repro_specs")
        if not os.path.isdir(d):
            self.skipTest("no example specs")
        specs = sorted(f for f in os.listdir(d) if f.endswith(".json"))
        self.assertTrue(specs, "no specs found")
        for f in specs:
            spec = json.load(open(os.path.join(d, f), encoding="utf-8"))
            rep = ra.run(spec, base_dir=d)
            self.assertTrue(rep["all_match"], "%s: %s" % (f, rep["diffs"]))


if __name__ == "__main__":
    unittest.main()
