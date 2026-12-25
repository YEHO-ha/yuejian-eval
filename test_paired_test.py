"""paired_test: two accuracy numbers can differ by noise; a paired design on the same items is far sharper."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))

import paired_test as pt  # noqa: E402

ZH = os.path.join(HERE, "examples", "canto_legal", "canto_test360_zh_probs.jsonl")
YUE = os.path.join(HERE, "examples", "canto_legal", "canto_test360_probs.jsonl")


def _rec(rid, gold, pred, conf=0.8):
    rest = (1 - conf) / 2
    probs = {"supports": [conf, rest, rest], "refutes": [rest, conf, rest],
             "insufficient": [rest, rest, conf]}[pred]
    return {"id": rid, "gold": gold, "order": ["supports", "refutes", "insufficient"], "probs": probs}


class McnemarTest(unittest.TestCase):
    def test_no_discordant_pairs_is_p_one(self):
        out = pt.mcnemar([1, 0, 1], [1, 0, 1])
        self.assertEqual(out["b"], 0)
        self.assertEqual(out["c"], 0)
        self.assertEqual(out["p"], 1.0)

    def test_strongly_asymmetric_discordance_is_significant(self):
        a = [1] * 20 + [0] * 2
        b = [0] * 20 + [1] * 2
        out = pt.mcnemar(a, b)
        self.assertEqual((out["b"], out["c"]), (20, 2))
        self.assertLess(out["p"], 0.001)

    def test_symmetric_discordance_is_not_significant(self):
        a = [1, 0] * 8
        b = [0, 1] * 8
        self.assertGreater(pt.mcnemar(a, b)["p"], 0.99)


class BootstrapTest(unittest.TestCase):
    def test_identical_sides_give_zero_ci(self):
        out = pt.paired_bootstrap([1, 1, 0, 0, 1], [1, 1, 0, 0, 1], boot=300)
        self.assertEqual(out["mean_diff"], 0.0)
        self.assertEqual(out["ci"], [0.0, 0.0])

    def test_ci_excludes_zero_when_every_item_favours_a(self):
        out = pt.paired_bootstrap([1] * 10, [0] * 10, boot=500)
        self.assertEqual(out["mean_diff"], 1.0)
        self.assertGreater(out["ci"][0], 0.5)


class CompareTest(unittest.TestCase):
    def test_alignment_uses_shared_ids_and_ignores_extras(self):
        a = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "refutes"),
             "9": _rec("9", "supports", "supports")}
        b = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "supports")}
        rep = pt.compare(a, b, boot=200)
        self.assertEqual(rep["n"], 2)
        self.assertEqual(rep["acc"], {"A": 1.0, "B": 0.5})
        self.assertEqual(rep["diff"], 0.5)
        self.assertEqual(rep["prediction_shifts"], {"refutes->supports": 1})

    def test_real_zh_vs_yue_gap_is_reported_with_a_test(self):
        if not (os.path.exists(ZH) and os.path.exists(YUE)):
            self.skipTest("fixtures not shipped")
        rep = pt.compare(pt._load(ZH), pt._load(YUE), boot=1000, name_a="zh", name_b="yue")
        self.assertEqual(rep["n"], 360)
        self.assertGreater(rep["acc"]["zh"], rep["acc"]["yue"])
        self.assertLess(rep["mcnemar"]["p"], 0.10)          # measured: .0288
        self.assertLess(rep["bootstrap"]["ci"][0], rep["diff"])

    def test_no_shared_ids_is_an_error_not_a_crash(self):
        rep = pt.compare({"1": _rec("1", "supports", "supports")}, {"2": _rec("2", "supports", "supports")})
        self.assertIn("error", rep)
        self.assertEqual(rep["n"], 0)


class EqualCoverageTest(unittest.TestCase):
    def test_abstention_is_not_a_free_lunch(self):
        # A answers everything correctly; B answers 2 of 3, correctly, and abstains on the hard one.
        # Headline accuracy on answered items favours B, but only A actually covers the item.
        a = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "refutes"),
             "3": _rec("3", "supports", "supports")}
        b = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "refutes"),
             "3": _rec("3", "supports", "insufficient")}
        rep = pt.compare_equal_coverage(a, b, boot=200, name_a="answers_all", name_b="abstains")
        self.assertEqual(rep["n"], 3)
        self.assertEqual(rep["n_equal_coverage"], 2)
        self.assertEqual(rep["coverage"]["answers_all"], 1.0)
        self.assertAlmostEqual(rep["coverage"]["abstains"], 0.6667, places=3)
        self.assertEqual(rep["equal_coverage"]["n"], 2)
        self.assertIn("abstention as a wrong answer", rep["note"])

    def test_equal_coverage_keeps_only_shared_items(self):
        a = {str(i): _rec(str(i), "supports", "supports") for i in range(4)}
        b = {str(i): _rec(str(i), "supports", "supports") for i in range(4)}
        rep = pt.compare_equal_coverage(a, b, boot=100)
        self.assertEqual(rep["n_equal_coverage"], 4)
        self.assertEqual(rep["equal_coverage"]["diff"], 0.0)

    def test_real_arm_gain_is_mostly_abstention_removal(self):
        """The measured W30 fact, pinned: full-360 gain is large, equal-coverage gain is modest."""
        yue = os.path.join(HERE, "examples", "canto_legal", "canto_test360_g34arm_probs.jsonl")
        if not (os.path.exists(YUE) and os.path.exists(yue)):
            self.skipTest("W30 arm dump not present")
        rep = pt.compare_equal_coverage(pt._load(YUE), pt._load(yue), boot=500,
                                        name_a="baseline", name_b="yue_arm")
        self.assertEqual(rep["n_equal_coverage"], 297)
        self.assertAlmostEqual(rep["full"]["acc"]["baseline"], 0.6806, places=3)
        self.assertAlmostEqual(rep["equal_coverage"]["acc"]["baseline"], 0.8249, places=3)
        self.assertGreater(rep["full"]["diff"] * -1, 0.15)          # >15pp headline
        self.assertLess(rep["equal_coverage"]["diff"] * -1, 0.08)   # <8pp at equal coverage


class CliTest(unittest.TestCase):
    def test_cli_writes_report(self):
        if not os.path.exists(ZH):
            self.skipTest("fixture missing")
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "p.json")
            rc = pt.main(["--a", ZH, "--b", YUE, "--boot", "200", "--out", out])
            self.assertEqual(rc, 0)
            with open(out, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["n"], 360)


class PairedMdeTest(unittest.TestCase):
    """Item3 discipline: McNemar must be on per-item CORRECTNESS (not macro-F1), and a non-significant p
    must never be read as equivalence -- the report exposes `mde` and a `note` saying so."""

    def test_mcnemar_counts_item_correctness_not_f1(self):
        # 4 items. A right on 3, B right on 3 -> equal accuracy. Discordance is 1 vs 1 (symmetric) -> p=1.
        a = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "refutes"),
             "3": _rec("3", "insufficient", "insufficient"), "4": _rec("4", "supports", "refutes")}
        b = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "refutes"),
             "3": _rec("3", "insufficient", "supports"), "4": _rec("4", "supports", "supports")}
        rep = pt.compare(a, b, boot=200)
        # discordant pairs come from per-item correctness: b=A-right&b-wrong (item4), c=B-right&a-wrong (item3)
        self.assertEqual((rep["mcnemar"]["b"], rep["mcnemar"]["c"]), (1, 1))
        self.assertEqual(rep["diff"], 0.0)
        self.assertGreater(rep["mcnemar"]["p"], 0.99)

    def test_mde_and_non_equivalence_note_present(self):
        a = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "refutes"),
             "3": _rec("3", "supports", "supports"), "4": _rec("4", "refutes", "refutes")}
        b = {"1": _rec("1", "supports", "supports"), "2": _rec("2", "refutes", "refutes"),
             "3": _rec("3", "supports", "refutes"), "4": _rec("4", "refutes", "supports")}
        rep = pt.compare(a, b, boot=200)
        self.assertIn("mde", rep)
        self.assertIsNotNone(rep["mde"])
        self.assertGreater(rep["mde"], 0.0)
        self.assertIn("discordant_rate", rep)
        self.assertIn("NOT equivalence", rep["note"])


if __name__ == "__main__":
    unittest.main()
