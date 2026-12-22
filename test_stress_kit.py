import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
import stress_kit as sk  # noqa: E402

PAIRS = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "examples", "stress_w03", "stress_w03_pairs.jsonl")


class StressKitTest(unittest.TestCase):
    def setUp(self):
        self.pairs = sk.load_pairs(PAIRS)

    def test_validate_shipped_set(self):
        ok, rep = sk.validate(self.pairs)
        self.assertTrue(ok, rep["problems"])
        self.assertGreaterEqual(rep["n_pairs"], 36)
        for cat, n in rep["per_category"].items():
            self.assertGreaterEqual(n, 5, cat)

    def test_validate_catches_wrong_expected(self):
        bad = [dict(self.pairs[0], expected_probe="supports")]
        ok, rep = sk.validate(bad, min_per_category=1)
        self.assertFalse(ok)
        self.assertTrue(any("expected_probe" in p for p in rep["problems"]))

    def test_validate_needs_balance(self):
        ok, rep = sk.validate([p for p in self.pairs if p["category"] == "entity"], min_per_category=5)
        self.assertFalse(ok)
        self.assertTrue(any("has" in p for p in rep["problems"]))

    def test_score_fixed_denominator_and_unknown(self):
        probe = [{"id": p["id"], "relation": p["expected_probe"]} for p in self.pairs[:-1]]  # last one unknown
        out = sk.score(self.pairs, probe)
        self.assertEqual(out["n_pairs"], len(self.pairs))
        self.assertEqual(out["unknown"], 1)
        cat = {r["category"]: r for r in out["per_category"]}
        for r in cat.values():
            self.assertEqual(r["n"], len([p for p in self.pairs if p["category"] == r["category"]]))

    def test_score_reports_confusions(self):
        probe = [{"id": p["id"], "relation": ("supports" if p["category"] == "negation" else p["expected_probe"])}
                 for p in self.pairs]
        out = sk.score(self.pairs, probe)
        cat = {r["category"]: r for r in out["per_category"]}
        self.assertEqual(cat["negation"]["right"], 0)
        self.assertTrue(any(c["category"] == "negation" for c in out["confusions"]))

    def test_hold_acc(self):
        hold = [{"id": p["id"], "relation": "supports"} for p in self.pairs]
        out = sk.score(self.pairs, [], hold)
        self.assertEqual(out["hold_gold_acc"]["acc"], 1.0)
        self.assertEqual(out["unknown"], len(self.pairs))

    def test_cli_validate(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = sk.main(["x", "validate", PAIRS])
        self.assertEqual(rc, 0)
        self.assertIn("per_category", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
